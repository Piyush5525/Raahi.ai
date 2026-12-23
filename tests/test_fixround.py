"""Fix round 1: gates, wrong way, restart, recorder status. Expected results written before the code.

FICTIONAL map as in test_api.py: main road A-B-C-D (500 m steps), north loop B-E-F-C (600 m longer, 60 s).
"""
import json
import random
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bus_recorder as br  # noqa: E402
from api_app import create_app  # noqa: E402
from api_service import Service  # noqa: E402
from api_store import Store  # noqa: E402
from eta_network import Edge, Network  # noqa: E402
from route_engine import CFG, Engine, Gate, Router, Speed  # noqa: E402
from test_api import PASSWORDS, XY, Fictional, kinds, latlon, roads, world  # noqa: E402, F401
from test_route import World  # noqa: E402

MIDDLE = {"AB": (250, 0), "BC": (750, 0), "CD": (1250, 0), "BE": (500, 150), "FC": (1000, 150)}


def gate(engine, road, restricted=False, locked_tag=False):
    """A gate in the middle of a road, across both directions."""
    a, b = road
    edges = tuple(i for i, e in enumerate(engine.router.net.edges) if {e.u, e.v} == {a, b})
    return Gate(f"gate-{road}", MIDDLE[road], edges, restricted, locked_tag, f"road {road}")


def gated(*gates, max_added=None, marks=None, world=None):
    w = world or World()
    if max_added is not None:
        w.engine.cfg = {**w.engine.cfg, "gates": {"max_added_s": max_added}}
    w.engine.set_gates([gate(w.engine, road, **options) for road, options in gates])
    w.engine.marks = dict(marks or {})
    return w


def gate_words(plan):
    return [w for w in plan.warnings if "gate" in w]


# ---- gates -----------------------------------------------------------------

def test_three_minutes_is_the_configured_limit():
    assert CFG["gates"]["max_added_s"] == 180


def test_a_gate_free_route_is_chosen_when_it_adds_little():
    w = gated(("BC", {}))                      # gate-free is 60 s longer
    plan = w.trip().route
    assert w.name(plan.path) == "north" and gate_words(plan) == [] and plan.gates == []


def test_the_gate_is_used_with_a_warning_when_gate_free_adds_too_much():
    w = gated(("BC", {}), max_added=30)
    plan = w.trip().route
    assert w.name(plan.path) == "direct" and len(gate_words(plan)) == 1 and plan.gates == ["gate-BC"]


def test_a_gate_tagged_locked_is_blocked_until_marked_open():
    # changed in fix round 2 on the user's instruction: before, it was passed with a "tagged locked" note
    w = gated(("BC", {"locked_tag": True}), max_added=0)
    assert w.name(w.trip().route.path) == "north"
    w = gated(("BC", {"locked_tag": True}), max_added=0, marks={"gate-BC": "open"})
    plan = w.trip().route
    assert w.name(plan.path) == "direct" and gate_words(plan) == [] and plan.gates == []


def test_a_private_gate_is_never_a_short_cut():
    w = gated(("BC", {"restricted": True}), max_added=0)
    assert w.name(w.trip().route.path) == "north"


def test_a_private_gate_is_used_when_the_trip_ends_inside():
    w = gated(("CD", {"restricted": True}))
    plan = w.trip().route
    assert w.name(plan.path) == "direct" and "private" in gate_words(plan)[0]


def test_a_private_gate_is_used_when_the_trip_starts_inside():
    w = gated(("CD", {"restricted": True}))
    trip = Trip_(w, "D", "A")
    assert trip.route and trip.route.gates == ["gate-CD"]


def Trip_(w, origin, goal):
    from route_engine import Trip

    return Trip(w.engine, XY[origin], XY[goal])


def test_a_locked_gate_is_blocked():
    w = gated(("BC", {}), max_added=0, marks={"gate-BC": "locked"})
    assert w.name(w.trip().route.path) == "north"


def test_a_locked_gate_is_blocked_even_for_a_trip_that_ends_inside():
    w = gated(("CD", {"restricted": True}), marks={"gate-CD": "locked"})
    trip = w.trip()
    assert trip.route is None and "no legal route" in trip.message


def test_a_gate_marked_open_is_an_ordinary_road():
    w = gated(("BC", {"restricted": True}), marks={"gate-BC": "open"})
    plan = w.trip().route
    assert w.name(plan.path) == "direct" and gate_words(plan) == [] and plan.gates == []


def test_locking_a_gate_ahead_reroutes_and_one_behind_does_not():
    for driven, expected, version in ((200, "north", 2), (900, "direct", 1)):
        w = gated(("BC", {}), max_added=0)
        trip = w.trip()
        trip.advance(driven)
        w.engine.marks["gate-BC"] = "locked"
        trip.check()
        assert (trip.version, trip.route is not None) == (version, True)
        if version == 1:
            assert w.name(trip.route.path) == expected
        else:
            assert not set(trip.ahead()[0]) & {w.id("B", "C")}


def test_locking_the_gate_on_the_road_being_driven_leaves_no_legal_route():
    w = gated(("BC", {}), max_added=0)
    trip = w.trip()
    trip.advance(600)                           # on B-C, 100 m before the gate
    w.engine.marks["gate-BC"] = "locked"
    trip.check()
    assert trip.route is None and "no legal route" in trip.message


# ---- gates over the API ----------------------------------------------------

def with_gate(world, road="BC", **options):
    engine = world.service.env.engine
    engine.set_gates([gate(engine, road, **options)])
    engine.cfg = {**engine.cfg, "gates": {"max_added_s": 0}}


def mark(world, state, user="op1", version=0, reason="guard confirmed by phone"):
    return world.post(user, "/gates/gate-BC/status",
                      {"state": state, "reason": reason, "expected_version": version})


def test_a_trip_through_a_gate_shows_it_and_warns(world):
    with_gate(world)
    trip = world.trip()
    assert [g["id"] for g in trip["gates"]] == ["gate-BC"] and trip["gates"][0]["lat"] and "gate" in kinds(trip)


def test_only_an_operator_or_authority_marks_a_gate_with_a_reason_and_audit(world):
    with_gate(world)
    assert mark(world, "locked", user="driver1").status_code == 403
    assert world.get("driver1", "/gates").status_code == 403
    assert mark(world, "locked", reason="  ").status_code == 422
    reply = mark(world, "locked", user="auth1")
    assert reply.status_code == 200 and reply.json()["mark"] == "locked" and reply.json()["version"] == 1
    assert reply.json()["audit"][-1]["actor"] == "auth1" and reply.json()["audit"][-1]["reason"]


def test_locking_a_gate_reroutes_a_trip_and_opening_it_is_recorded(world):
    with_gate(world)
    trip = world.trip()
    assert roads(trip) == "ABCD"
    assert mark(world, "locked").status_code == 200
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD" and state["route"]["version"] == 2 and state["gates"] == []
    assert mark(world, "open", version=1).status_code == 200
    assert world.get("op1", "/gates").json()["gates"][0]["mark"] == "open"


def test_conflicting_gate_marks_are_refused_with_the_latest(world):
    with_gate(world)
    assert mark(world, "open").status_code == 200
    stale = mark(world, "locked", user="op2")                   # still looking at version 0
    assert stale.status_code == 409 and stale.json()["detail"]["latest_version"] == 1


def test_unknown_gate(world):
    assert world.post("op1", "/gates/nope/status",
                      {"state": "open", "reason": "x", "expected_version": 0}).status_code == 404


# ---- wrong way -------------------------------------------------------------

def drive(world, trip_id, xs, sigma=0, seed=1, y=0):
    rng, state = random.Random(seed), None
    for x in xs:
        state = world.at(trip_id, x + rng.gauss(0, sigma), y + rng.gauss(0, sigma))
    return state


def test_driving_back_along_the_route_is_noticed_and_rerouted(world):
    trip = world.trip()
    drive(world, trip["id"], range(20, 301, 40))
    state = drive(world, trip["id"], range(292, 171, -8))        # all of it on the route line
    assert state["route"]["version"] == 2 and roads(state).startswith("BA") and "route_changed" in kinds(state)


def test_wrong_way_from_the_very_start(world):
    trip = world.trip(origin="B", to="D")
    state = drive(world, trip["id"], range(500, 371, -8))
    assert state["route"]["version"] == 2 and roads(state).startswith("BA")


@pytest.mark.parametrize("seed", range(5))
def test_gps_noise_on_a_stopped_vehicle_is_not_wrong_way(world, seed):
    trip = world.trip()
    drive(world, trip["id"], range(20, 301, 40))
    state = drive(world, trip["id"], [300] * 120, sigma=8, seed=seed)
    assert state["route"]["version"] == 1


@pytest.mark.parametrize("seed", range(5))
def test_gps_noise_on_a_slow_vehicle_going_the_right_way_is_not_wrong_way(world, seed):
    trip = world.trip()
    state = drive(world, trip["id"], range(20, 481, 4), sigma=8, seed=seed)
    assert state["route"]["version"] == 1


@pytest.mark.parametrize("seed", range(5))
def test_wrong_way_is_noticed_through_gps_noise(world, seed):
    trip = world.trip()
    drive(world, trip["id"], range(20, 421, 40))
    state = drive(world, trip["id"], range(410, 180, -8), sigma=5, seed=seed)
    assert state["route"]["version"] == 2 and roads(state).startswith("BA")


class OneWay(Fictional):
    """The main road can only be driven eastwards; the north loop both ways."""

    def __init__(self):
        edges = [Edge(a, b, LineString([XY[a], XY[b]]), "primary", "Main") for a, b in ("AB", "BC", "CD")]
        edges += [Edge(u, v, LineString([XY[u], XY[v]]), "primary", "North")
                  for a, b in ("BE", "EF", "FC") for u, v in ((a, b), (b, a))]
        self.engine = Engine(Router(Network(edges), [Speed(36, 36, 36, "d assumption")] * len(edges)),
                             centre=(750, 0), radius_m=3000)
        self.engine.places = sorted(XY)
        self.engine.place_xy = __import__("numpy").array([XY[n] for n in self.engine.places])


def test_against_a_one_way_road_no_wrong_way_route_is_given(world):
    world.service.env = OneWay()
    trip = world.trip()
    drive(world, trip["id"], range(20, 421, 40))
    state = drive(world, trip["id"], range(410, 250, -8))
    assert state["route"] is None and "one-way" in state["message"]
    assert [a for a in state["alerts"] if a["kind"] == "no_route" and a.get("wrong_way")]
    world.closed_report(road="C-D", where=(1250, 0))             # something else changes: still no old route
    assert world.state(trip["id"])["route"] is None
    world.decide(world.get("op1", "/incidents").json()["incidents"][0]["id"], "reopen")
    state = drive(world, trip["id"], range(260, 381, 8))          # turned round: legal again
    assert state["route"] is not None


# ---- restart ---------------------------------------------------------------

def restart(world, tmp_path, env=None):
    service = Service(env or Fictional(), Store(tmp_path / "raahi.db"), world.clock)
    client = TestClient(create_app(service))
    world.service = service
    world.get = lambda user, path: client.get(path, headers=world.headers(user))   # the same login still works

    def post(user, path, body=None):
        world.clock.tick()
        return client.post(path, json=body or {}, headers=world.headers(user))

    world.post = post
    return service


def test_an_active_trip_survives_a_restart_without_repeating_alerts(world, tmp_path):
    trip = world.trip()
    world.at(trip["id"], 100)
    world.report(user="driver2", road="C-D", passability="closed", where=(1250, 0))     # unverified: warns
    world.closed_report(user="op2")
    before = world.state(trip["id"])
    restart(world, tmp_path)
    after = world.state(trip["id"])
    assert after["route"]["version"] == before["route"]["version"] == 2 and roads(after) == roads(before)
    assert [a["id"] for a in after["alerts"]] == [a["id"] for a in before["alerts"]]
    assert after["position"] == before["position"] and after["revision"] > before["revision"]
    assert world.store.track_size(trip["id"]) == 1
    assert world.at(trip["id"], 300)["route"]["version"] == 2                           # and it carries on


def test_closures_are_rechecked_before_any_guidance_after_a_restart(world, tmp_path):
    trip = world.trip()
    world.at(trip["id"], 100)
    saved = world.store.db.execute("SELECT * FROM trip_state").fetchall()
    world.closed_report()
    for row in saved:                                      # as if the server died before saving the new route
        world.store.db.execute("INSERT OR REPLACE INTO trip_state VALUES (?,?,?)", tuple(row))
    restart(world, tmp_path)
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD" and state["route"]["version"] == 2


def test_gate_marks_survive_a_restart(world, tmp_path):
    with_gate(world)
    assert mark(world, "locked").status_code == 200
    env = Fictional()
    env.engine.set_gates([gate(env.engine, "BC")])
    restart(world, tmp_path, env)
    assert roads(world.trip()) == "ABEFCD"


def test_an_ended_trip_does_not_come_back(world, tmp_path):
    trip = world.trip()
    world.at(trip["id"], 100)
    world.post("driver1", f"/trips/{trip['id']}/end")
    restart(world, tmp_path)
    assert world.get("driver1", f"/trips/{trip['id']}").status_code == 404


def test_a_long_abandoned_trip_is_ended_and_its_track_deleted(world, tmp_path):
    trip = world.trip()
    world.at(trip["id"], 100)
    world.clock.tick(13 * 3600)
    service = restart(world, tmp_path)
    assert trip["id"] not in service.trips and service.store.track_size(trip["id"]) == 0


def test_the_wrong_way_hold_survives_a_restart(world, tmp_path):
    world.service.env = OneWay()
    trip = world.trip()
    drive(world, trip["id"], range(20, 421, 40))
    drive(world, trip["id"], range(410, 250, -8))
    restart(world, tmp_path, OneWay())
    assert world.state(trip["id"])["route"] is None


# ---- recorder status -------------------------------------------------------

def state_file(folder, **change):
    state = {"running": True, "stopped_because": "", "heartbeat": 10_000, "pid": 1, "last_ok": 10_000, "hour": "x",
             "requests": 1, "good": 1, "errors": 0, "rows": 1, "repeats": 0, "outside": 0, "gaps": 0, **change}
    (folder / "status.json").write_text(json.dumps(state), encoding="utf-8")


def test_status_says_plainly_when_the_recorder_is_not_running(tmp_path):
    state_file(tmp_path, running=False, stopped_because="Ctrl+C")
    text = br.status(tmp_path, now=10_000 + 3600)
    assert text.startswith("stopped: Ctrl+C") and "NOT RUNNING" in text and "60 min ago" in text


def test_status_of_a_recorder_that_died_silently(tmp_path):
    state_file(tmp_path)
    assert "NOT RUNNING" in br.status(tmp_path, now=10_000 + 600)


def test_status_of_a_running_recorder_that_gets_no_data(tmp_path):
    state_file(tmp_path, heartbeat=20_000)
    text = br.status(tmp_path, now=20_000)
    assert text.startswith("RUNNING") and "NO GOOD POLL" in text and "NOT RUNNING" not in text


# ---- found on review (expected results written before the fixes) -------------------------------------------

def test_a_gated_way_in_is_not_taken_just_because_the_way_out_is_gated():
    """D can be left only through a gate, but there is a gate-free way in: B-D, a bend 38 s longer than B-C-D."""
    xy = {"A": (0, 0), "B": (500, 0), "C": (1000, 0), "D": (1000, 500)}
    lines = [("A", "B"), ("B", "A"), ("B", "C"), ("C", "B"), ("C", "D"), ("D", "C"), ("B", "D")]
    edges = [Edge(u, v, LineString([xy[u], (500, 800), xy[v]] if u + v == "BD" else [xy[u], xy[v]]), "primary", u + v)
             for u, v in lines]
    engine = Engine(Router(Network(edges), [Speed(36, 36, 36, "d assumption")] * len(edges)), centre=(500, 0),
                    radius_m=3000)
    engine.places = sorted(xy)
    engine.place_xy = __import__("numpy").array([xy[n] for n in engine.places])
    entry, way_out = lines.index(("C", "D")), lines.index(("D", "C"))
    engine.set_gates([Gate("entry", (1000, 250), (entry,), road="CD"), Gate("exit", (1000, 300), (way_out,))])
    plan = engine.route("D", origin="A")
    assert [edges[i].name for i in plan.path] == ["AB", "BD"] and plan.gates == []


def test_an_avoidable_gate_is_avoided_even_when_the_destination_has_its_own_gate():
    w = gated(("CD", {}), ("BC", {}))
    plan = w.trip().route
    assert w.name(plan.path) == "north" and plan.gates == ["gate-CD"]


def test_a_gate_that_has_been_passed_is_no_longer_shown(world):
    with_gate(world)
    trip = world.trip()
    state = drive(world, trip["id"], (100, 600, 900, 1100))
    assert state["gates"] == [] and "gate" not in kinds(state)
    assert world.get("op1", "/gates").json()["gates"] == []
