"""The turns that are read out, what a turn costs, and the road in front of a hospital."""
from types import SimpleNamespace as Bag

import pytest

import simulator
from v1.providers.google import turns
from v1.providers.mapbox import MapboxRoutes
from ways import Ways


class Road:
    def __init__(self, name, length, start, end=None):
        self.name, self.length, self.a, self.b = name, length, start, start if end is None else end

    def bearing(self, metres):
        return self.a if metres < self.length / 2 else self.b


def said(roads, listed, offset=0.0):
    engine = Bag(router=Bag(net=Bag(edges=roads)), cfg={"turns": {"angle_deg": 35}}, turn_list=lambda path, off: listed)
    return [(s["m"], s["turn"], s["road"]) for s in Ways.steps(engine, list(range(len(roads))), offset)]


def test_a_slip_road_is_a_turn_where_it_begins():
    roads = [Road("Old", 900, 130), Road("", 115, 98, 57), Road("", 17, 68), Road("New", 200, 40)]
    assert said(roads, [(1032, "continue", "New")]) == [(900, "left", "New")]
    assert said(roads, [(932, "continue", "New")], 100.0) == [(800, "left", "New")]


def test_a_road_that_only_changes_its_name_is_no_turn():
    assert said([Road("Old", 300, 90), Road("New", 200, 95)], [(300, "continue", "New")]) == [(300, "continue", "New")]


def test_crossing_a_divided_road_is_one_turn_and_back_again_is_a_u_turn():
    roads = [Road("A", 300, 0), Road("", 12, 90), Road("B", 200, 180)]
    assert said(roads, [(300, "right", ""), (312, "right", "B")]) == [(300, "uturn", "B")]
    roads[2] = Road("B", 200, 95)
    assert said(roads, [(300, "right", ""), (312, "right", "B")]) == [(300, "right", "B")]


def test_what_lies_behind_is_not_read_out():
    assert said([Road("A", 300, 0), Road("B", 200, 90)], [(-20, "right", "B")], 320.0) == []


def test_the_turns_of_the_providers():
    leg = {"steps": [{"distance": 70, "maneuver": {"type": "depart"}}, {"distance": 300, "name": "MG Road", "maneuver": {"type": "turn", "modifier": "left", "instruction": "Turn left onto MG Road."}},
                     {"distance": 0, "maneuver": {"type": "arrive"}}]}
    assert MapboxRoutes._steps(leg) == [{"m": 70, "turn": "left", "road": "MG Road", "text": "Turn left onto MG Road."}]
    route = {"legs": [{"steps": [{"distanceMeters": 70, "navigationInstruction": {"maneuver": "DEPART", "instructions": "Head north"}},
                                 {"distanceMeters": 400, "navigationInstruction": {"maneuver": "TURN_SLIGHT_RIGHT", "instructions": "Slight right\nToll road"}},
                                 {"distanceMeters": 90, "navigationInstruction": {"maneuver": "UTURN_LEFT", "instructions": "Make a U-turn"}}]}]}
    assert turns(route) == [{"m": 70, "turn": "slight right", "road": "", "text": "Slight right"}, {"m": 470, "turn": "uturn", "road": "", "text": "Make a U-turn"}]
    assert turns({}) == [] and MapboxRoutes._steps({}) == []


@pytest.fixture(scope="module")
def city():
    from v1.roads import DATA

    if not (DATA / "roads.graphml").exists():
        pytest.skip("the road map of Gurugram is not on this computer")
    import city_map

    return city_map.GurugramEnvironment(), city_map.DEMO["hospitals"]


def test_medanta_is_reached_by_the_road_of_its_address(city):
    env, hospitals = city
    at = {h["id"]: env.engine.snap(env.xy(h["lat"], h["lon"])) for h in hospitals}
    for other in (k for k in at if k != "H001"):
        for a, b in ((other, "H001"), ("H001", other)):
            plan = env.engine.route(at[b], origin=at[a])
            ends = env.engine.router.net.edges[plan.path[-1 if b == "H001" else 0]]
            assert plan.ok and ends.name == "Chowdhury Baktawar Singh Road", (a, b, ends.name)


def test_the_time_of_a_way_counts_its_turns_and_the_pieces_add_up(city):
    env, hospitals = city
    e, r = env.engine, env.engine.router
    at = {h["id"]: e.snap(env.xy(h["lat"], h["lon"])) for h in hospitals}
    plan, ways = e.route(at["H002"], origin=at["H001"]), object.__new__(Ways)
    ways.env = env
    turning = sum(r.turning(a, b) for a, b in zip(plan.path, plan.path[1:]))
    kept, r.turn_s = r.turn_s, None
    try:
        plain = e.time_of(plan.path, 0.0, e.board.state())[0]
    finally:
        r.turn_s = kept
    assert turning > 0 and e.time_of(plan.path, 0.0, e.board.state())[0] == pytest.approx(plain + turning)
    assert sum(leg["seconds"] for leg in ways._legs(e, plan.path, 0.0)) == pytest.approx(plan.eta_s, rel=0.02)


def test_the_simulator_is_started_once_and_only_with_its_fixed_command(monkeypatch, tmp_path):
    door, seen = simulator.Door(port=9), []
    monkeypatch.setattr(door, "running", lambda: False)
    monkeypatch.setattr(simulator.subprocess, "Popen", lambda command, **more: seen.append(command) or Bag(poll=lambda: None, terminate=lambda: None))
    assert door.start() is True and door.start() is False and len(seen) == 1
    assert seen[0][1].endswith("api_run.py") and seen[0][2:] == ["--simulator", "--port", "9"]


def test_a_pass_opens_the_simulator_once_for_a_minute_and_for_nobody_else(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setattr(simulator, "KEY", tmp_path / "simulator.key")
    people = {"operator": {"role": "operator"}, "driver": {"role": "driver"}}
    app = FastAPI()
    simulator.add(app, None, Bag(store=Bag(user=people.get), session=lambda role, name: {"token": "t", "role": role, "username": name}))
    with TestClient(app) as c:
        def enter(ticket):
            return c.post("/v1/simulator/enter", json={"ticket": ticket}).status_code
        good = simulator.make_pass("operator", "operator")
        text, sign = good.split(".")
        assert enter(text + "." + "0" * 64) == enter("") == enter("é.x") == enter(text) == 401
        assert enter(good) == 200 and enter(good) == 401
        # a role that the simulator does not know, a person it does not know, and a role that is not that of the person
        assert enter(simulator.make_pass("driver", "driver")) == enter(simulator.make_pass("nobody", "operator")) == enter(simulator.make_pass("driver", "operator")) == 401
        late = simulator.make_pass("operator", "operator")
        now = simulator.time.time()
        monkeypatch.setattr(simulator.time, "time", lambda: now + simulator.PASS_S + 1)
        assert enter(late) == 401
        forged = simulator.make_pass("operator", "operator")
        (tmp_path / "simulator.key").write_text("11" * 32, encoding="ascii")
        assert enter(forged) == 401
