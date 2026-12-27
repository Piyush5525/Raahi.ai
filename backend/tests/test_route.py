"""Runs the FICTIONAL scenarios in backend/src/route_cases.py and compares them with the expectations written first."""
import copy
import random
import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from eta_network import Edge, Network  # noqa: E402
from route_cases import EXPECTED  # noqa: E402
from route_engine import CFG, CLEAR, CLOSED, PARTIAL, WARNING, Engine, Router, Speed, Trip, Update  # noqa: E402

XY = {"A": (0, 0), "B": (500, 0), "C": (1000, 0), "D": (1500, 0), "E": (500, 300), "F": (1000, 300)}


class World:
    def __init__(self, flyover=False, one_way_north=False, banned=(), factor=None):
        self.edges = []
        for a, b in ("AB", "BC", "CD", "BE", "EF", "FC"):
            name = "Main" if a + b in ("AB", "BC", "CD") else "North"
            self.add(a, b, name)
            if not (one_way_north and name == "North"):
                self.add(b, a, name)
        if one_way_north:  # the north loop can only be driven from C to B
            self.edges = [e for e in self.edges if e.name == "Main"]
            for a, b in ("CF", "FE", "EB"):
                self.add(a, b, "North")
        if flyover:
            self.add("B", "C", "Flyover", "bridge=yes")
            self.add("C", "B", "Flyover", "bridge=yes")
        network = Network(self.edges)
        cfg = copy.deepcopy(CFG)
        if factor:
            cfg["status"]["partial_speed_factor"] = factor
        speeds = [Speed(36, 36, 36, "d assumption")] * len(self.edges)
        sequences = [tuple(self.id(*pair) for pair in b) for b in banned]
        self.engine = Engine(Router(network, speeds, sequences), centre=(750, 0), radius_m=2000, cfg=cfg)

    def add(self, a, b, name, level=""):
        self.edges.append(Edge(a, b, LineString([XY[a], XY[b]]), "primary", name, level))

    def id(self, a, b, level=""):
        return next(i for i, e in enumerate(self.edges) if (e.u, e.v, e.level) == (a, b, level))

    def trip(self):
        return Trip(self.engine, XY["A"], XY["D"])

    def name(self, path):
        if path is None:
            return None
        nodes = "".join(self.edges[path[0]].u) + "".join(self.edges[i].v for i in path)
        if nodes == "ABEFCD":
            return "north"
        if nodes == "ABCD":
            if not any(e.level for e in self.edges):
                return "direct"
            return "direct via flyover" if any(self.edges[i].level for i in path) else "direct via ground"
        return nodes


def say(world, trip):
    path = trip.route.path if trip.route else None
    closed = {e for e, s in world.engine.board.state().items() if s[0] == CLOSED}
    offered = [p.path for p in trip.route.alternatives] if trip.route else []
    return {"route": world.name(path), "version": trip.version,
            "metres": round(trip.route.metres) if trip.route else None,
            "eta_s": round(trip.route.eta_s) if trip.route else None,
            "uses_closed": bool(closed & set(trip.ahead()[0])) or any(closed & set(p) for p in offered),
            "warned": bool(trip.route and trip.route.warnings),
            "says_no_route": "no legal route" in trip.message, "says_not_supported": "not supported" in trip.message}


def update(world, seq, state, *edges, source="incident-1"):
    return Update(source, seq, state, tuple(world.id(*e) for e in edges), "test")


def simple(state, *edges, world=None, before=0):
    """A trip, optionally driven `before` metres, then one status message."""
    world = world or World()
    trip = world.trip()
    if before:
        trip.advance(before)
    trip.update(update(world, 1, state, *edges))
    return say(world, trip)


def partial(factor, updates):
    world = World(factor=factor)
    trip = world.trip()
    for seq in range(1, updates + 1):
        trip.update(update(world, seq, PARTIAL, "BC"))
    return say(world, trip)


def no_route():
    return simple(CLOSED, "BC", "BE")


def reopening():
    world = World()
    trip = world.trip()
    trip.update(update(world, 1, CLOSED, "BC"))
    trip.update(update(world, 2, CLEAR, "BC"))
    return {**say(world, trip), "new_trip_route": world.name(world.trip().route.path)}


def reopening_after_none():
    world = World()
    trip = world.trip()
    trip.update(update(world, 1, CLOSED, "BC", "BE"))
    trip.update(update(world, 2, CLEAR, "BC", "BE"))
    return say(world, trip)


def late_update():
    world = World()
    trip = world.trip()
    trip.update(update(world, 5, CLOSED, "BC"))
    accepted = trip.update(update(world, 4, CLEAR, "BC"))
    return {**say(world, trip), "late_accepted": accepted}


def duplicate():
    world = World()
    trip = world.trip()
    trip.update(update(world, 1, CLOSED, "BC"))
    trip.update(update(world, 1, CLOSED, "BC"))                      # the same message again
    trip.update(update(world, 2, CLOSED, "BC"))                      # and repeated with a newer number
    trip.update(update(world, 1, CLOSED, "BC", source="incident-2"))  # and a second report of it
    return say(world, trip)


def gps_lost(back):
    world = World()
    trip = world.trip()
    trip.advance(200)
    trip.lose_gps()
    trip.update(update(world, 1, CLOSED, "BC"))
    if back:
        trip.regain_gps(world.id("A", "B"), 300)
    return say(world, trip)


def outside():
    world = World()
    trip = Trip(world.engine, XY["A"], (100_000, 0))
    return say(world, trip)


def banned_turn():
    world = World(banned=[("AB", "BC")])
    return say(world, world.trip())


def normal():
    world = World()
    return say(world, world.trip())


def new_trip_while_partial():
    world = World(factor=0.1)
    world.engine.board.apply(update(world, 1, PARTIAL, "BC"))
    return say(world, world.trip())


RUN = {
    "normal trip": normal,
    "closure ahead": lambda: simple(CLOSED, "BC"),
    "closure behind": lambda: simple(CLOSED, "AB", before=700),
    "closure on the opposite side": lambda: simple(CLOSED, "CB"),
    "flyover closed, road below open": lambda: flyover_case("bridge=yes"),
    "road below closed, flyover open": lambda: flyover_case(""),
    "unverified report": lambda: simple(WARNING, "BC"),
    "partial, slower way still faster": lambda: partial(0.5, 1),
    "partial, detour saves under 1 min": lambda: partial(0.35, 3),
    "partial, detour saves over 1 min, first check": lambda: partial(0.25, 1),
    "partial, detour saves over 1 min, second check": lambda: partial(0.25, 2),
    "new trip while partial": new_trip_while_partial,
    "no legal route": no_route,
    "closure on the road being driven": lambda: simple(CLOSED, "BC", before=700),
    "reopening, saving under 3 min": reopening,
    "reopening after no route": reopening_after_none,
    "old update arrives late": late_update,
    "duplicate closure": duplicate,
    "destination outside the area": outside,
    "GPS lost, then closure": lambda: gps_lost(False),
    "GPS back after closure": lambda: gps_lost(True),
    "banned turn": banned_turn,
    "one-way loop against you": lambda: simple(CLOSED, "BC", world=World(one_way_north=True)),
}


def flyover_case(level):
    """Both the ground road and the flyover are there. The one to be closed is the faster, so it is used first."""
    world = World(flyover=True)
    closed = world.id("B", "C", level)
    world.engine.router.speeds[closed] = Speed(40, 40, 40, "d assumption")
    world.engine.router.vmax = 40 / 3.6
    trip = world.trip()
    assert closed in trip.route.path
    trip.update(Update("incident-1", 1, CLOSED, (closed,)))
    return say(world, trip)


def test_every_expected_case_has_a_run():
    assert set(RUN) == set(EXPECTED)


@pytest.mark.parametrize("name", list(EXPECTED))
def test_case(name):
    got = RUN[name]()
    assert not got["uses_closed"], "a closed link is on the route or an alternative"
    assert {k: got[k] for k in EXPECTED[name]} == EXPECTED[name]


def test_astar_and_dijkstra_agree_on_random_fictional_grids():
    rng = random.Random(3)
    edges = []
    for i in range(8):
        for j in range(8):
            for a, b in (((i, j), (i + 1, j)), ((i, j), (i, j + 1))):
                if max(b) < 8:
                    for u, v in ((a, b), (b, a)):
                        if rng.random() < 0.85:
                            edges.append(Edge(u, v, LineString([(u[0] * 100, u[1] * 100), (v[0] * 100, v[1] * 100)])))
    speeds = [Speed(s := rng.uniform(5, 50), s, s, "d assumption") for _ in edges]
    banned = [(i, j) for i, e in enumerate(edges) for j, f in enumerate(edges) if e.v == f.u and rng.random() < 0.05]
    engine = Engine(Router(Network(edges), speeds, banned))
    for _ in range(300):
        a, b = rng.sample(engine.places, 2)
        x = engine.route(b, origin=a, alternatives=False)
        y = engine.route(b, origin=a, alternatives=False, use_heuristic=False)
        assert x.ok == y.ok and x.eta_s == pytest.approx(y.eta_s)
        assert all((p, q) not in banned for p, q in zip(x.path, x.path[1:]))


# ---- turn restrictions read from OpenStreetMap form (expected results written before the code) ---------------

def fictional_osm():
    """Way 10 runs 1-2 into node 2; way 11 leaves 2 to 3 (a right turn); way 12 leaves 2 straight on to 4."""
    nodes = {n: {"lat": lat, "lon": lon} for n, (lon, lat) in
             {1: (0, 0), 2: (1, 0), 3: (1, -1), 4: (2, 0), 9: (9, 9)}.items()}
    ways = {10: {"nodes": [1, 2]}, 11: {"nodes": [2, 3]}, 12: {"nodes": [2, 4]}}
    return nodes, ways


def relation(rule, from_way, to_way, via=2):
    return {"tags": {"restriction": rule}, "members": [{"role": "from", "type": "way", "ref": from_way},
                                                       {"role": "via", "type": "node", "ref": via},
                                                       {"role": "to", "type": "way", "ref": to_way}]}


def place(rule, shapes, ends, to_way=11):
    from route_map import banned_sequences

    nodes, ways = fictional_osm()
    into, out = {}, {}
    for i, (u, v) in enumerate(ends):
        out.setdefault(u, []).append(i)
        into.setdefault(v, []).append(i)
    return banned_sequences([relation(rule, 10, to_way)], shapes, ends, nodes, ways, into, out)


def test_restriction_at_a_junction():
    shapes = [[(0, 0), (1, 0)], [(1, 0), (1, -1)], [(1, 0), (2, 0)]]
    ends = [(1, 2), (2, 3), (2, 4)]
    assert place("no_right_turn", shapes, ends)[0] == {(0, 1)}
    assert place("only_straight_on", shapes, ends, to_way=12)[0] == {(0, 1)}


def test_restriction_folded_inside_one_segment_bans_that_segment():
    shapes = [[(0, 0), (1, 0), (1, -1)], [(1, -1), (1, 0), (0, 0)]]  # node 2 is not a junction: one segment each way
    banned, counts = place("no_right_turn", shapes, [(1, 3), (3, 1)])
    assert banned == {(0,)} and counts["applied"] == 1              # only the direction that makes the turn


def test_restriction_using_a_road_outside_the_map_is_not_needed():
    banned, counts = place("no_right_turn", [[(0, 0), (1, 0)]], [(1, 2)], to_way=99)
    assert not banned and counts["not needed: uses a road that is not in this map"] == 1


def test_restriction_on_a_road_cut_off_the_routing_map_is_not_needed():
    banned, counts = place("no_right_turn", [[(1, 0), (1, -1)]], [(2, 3)])   # node 1 is in no segment
    assert not banned and counts["not needed: uses a road that is not in this map"] == 1


def test_route_through_a_mapped_gate_says_so():          # expected: a warning, and the route is still given
    world = World()
    world.engine.router.notes = {world.id("B", "C"): "passes a mapped gate that may be locked"}
    plan = world.trip().route
    assert world.name(plan.path) == "direct" and any("gate" in w for w in plan.warnings)


# ---- found on review (expected results written before the fixes) -------------------------------------------

def test_closure_ahead_is_not_hidden_by_one_behind_on_the_same_road():
    world = World()
    trip = world.trip()
    trip.advance(700)                                                # 200 m along B -> C
    bc = (world.id("B", "C"),)
    trip.update(Update("behind", 1, CLOSED, bc, offsets=(50,)))
    assert trip.route and trip.version == 1                          # already passed
    trip.update(Update("ahead", 1, CLOSED, bc, offsets=(400,)))
    assert trip.route is None and "no legal route" in trip.message
    for order in (("behind", 50), ("ahead", 400)), (("ahead", 400), ("behind", 50)):
        board = World().engine.board
        for name, offset in order:
            board.apply(Update(name, 1, CLOSED, bc, offsets=(offset,)))
        assert board.state()[bc[0]][1] == 400


def test_moving_along_a_route_that_passes_a_road_twice():
    world = World()
    trip = world.trip()
    ab, ba = world.id("A", "B"), world.id("B", "A")
    trip.route.path = [ab, ba, ab, world.id("B", "C")]               # contrived: only the bookkeeping is tested
    trip.advance(400)
    trip.advance(500)
    trip.advance(500)                                                # 1400 m: 400 m along the second A -> B
    assert trip.ahead() == ([ab, world.id("B", "C")], 400)


def test_trip_that_starts_at_its_destination():
    world = World()
    trip = Trip(world.engine, XY["A"], XY["A"])
    assert trip.route is None and trip.message == "already there" and not trip.advance(10)
    trip.update(update(world, 1, CLOSED, "BC"))
    assert trip.route is None


def write_report():
    """backend/results/route/cases_report.md: what was expected (written first) against what the engine did."""
    lines = ["# Routing scenarios (FICTIONAL roads, SIMULATED)", "", "Expected results were written before the engine.",
             "", "| scenario | expected | actual | same |", "|---|---|---|---|"]
    show = lambda d: ", ".join(f"{k}={'none' if v is None else v}" for k, v in d.items())
    for name, expected in EXPECTED.items():
        got = RUN[name]()
        actual = {k: got[k] for k in expected}
        lines.append(f"| {name} | {show(expected)} | {show(actual)} | {'yes' if actual == expected else 'NO'} |")
    out = Path(__file__).resolve().parent.parent / "results" / "route" / "cases_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    write_report()


def test_without_any_bus_recording_every_speed_is_a_labelled_assumption(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import pandas as pd

    import route_map
    monkeypatch.setattr(route_map.system4, "WORK", tmp_path)          # a fresh copy: nothing recorded yet
    monkeypatch.setattr(route_map.system4, "fingerprint", lambda: "x")
    pilot = route_map.PilotMap.__new__(route_map.PilotMap)
    pilot.network = SimpleNamespace(edges=[SimpleNamespace(highway="primary"), SimpleNamespace(highway="residential")])
    pilot.links, pilot.link_of = {}, [None, None]
    pilot.summary, pilot.usual = pilot._tables()
    assert pilot.has_bus_data() is False
    speeds = pilot.speeds(pd.Timestamp("2026-01-01 04:00", tz="UTC"))
    assert [s.source for s in speeds] == ["d assumption", "d assumption"]
    assert pilot.latest_time().tzinfo is not None


def test_fetch_waits_out_a_busy_map_server(tmp_path, monkeypatch):
    import requests

    import route_map
    replies = [502, 200, 504, 200]

    def post(*args, **kwargs):
        reply = requests.Response()
        reply.status_code, reply._content = replies.pop(0), b'{"elements": []}'
        return reply

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(route_map, "DATA", tmp_path)
    route_map.fetch(wait_s=0)
    assert replies == [] and (tmp_path / "hospitals.json").exists()
