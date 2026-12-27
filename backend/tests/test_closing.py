"""Closing a road: a report with no direction only warns; the operator chooses the road and the direction.

FICTIONAL map of test_api.py. B (500, 0) is a junction: "Main Road" (A-B, B-C) meets "North Road" (B-E).
Expected results written before the code.
"""
from api_service import Service
from api_store import Store
from test_api import Fictional, latlon, world  # noqa: F401  (world is a fixture)

MAIN = {"A-B", "B-A", "B-C", "C-B"}
NORTH = {"B-E", "E-B"}


def undirected(world, user="driver2", passability="unsure"):
    return world.report(user=user, road=None, where=(500, 0), direction="unknown", passability=passability)["incident_id"]


def roads_on_board(world, state):
    net = world.service.env.engine.router.net
    return {f"{net.edges[i].u}-{net.edges[i].v}" for i, (said, *_) in world.service.env.engine.board.state().items()
            if said == state}


def decide(world, incident, action="close", **choice):
    version = world.incident(incident)["version"]
    return world.post("op1", f"/incidents/{incident}/status",
                      {"action": action, "reason": "checked by phone", "expected_version": version, **choice})


def test_two_reports_with_no_direction_only_warn(world):
    trip = world.trip()
    world.at(trip["id"], 100)
    first = undirected(world)
    second = undirected(world, user="driver1")
    assert first and second
    world.clock.tick(31)
    state = world.at(trip["id"], 100)
    assert world.service.env.engine.delays == {}
    assert state["offer"] is None and state["route"]["version"] == 1
    assert roads_on_board(world, "closed") == set() and roads_on_board(world, "warning")
    assert any(a["kind"] == "warning" for a in state["alerts"])


def test_the_operator_is_offered_each_road_and_each_direction(world):
    shown = world.incident(undirected(world))
    choices = {c["road"]: {d["key"]: set(d["ids"]) for d in c["directions"]} for c in shown["choices"]}
    assert set(choices) == {"Main Road", "North Road"}
    assert choices["Main Road"] == {"E": {"A-B", "B-C"}, "W": {"B-A", "C-B"}, "both": MAIN}
    assert choices["North Road"] == {"N": {"B-E"}, "S": {"E-B"}, "both": NORTH}
    assert shown["road"] == "Main Road, North Road" and shown["chosen"] is None


def test_closing_needs_a_road_and_a_direction(world):
    incident = undirected(world)
    for choice in ({}, {"road": "Main Road"}, {"direction": "both"}, {"road": "Other Road", "direction": "both"},
                   {"road": "North Road", "direction": "E"}):
        for action in ("close", "partial"):
            assert decide(world, incident, action, **choice).status_code == 422, (action, choice)
    assert roads_on_board(world, "closed") == set()


def test_only_the_chosen_road_is_closed(world):
    incident = undirected(world)
    assert decide(world, incident, road="North Road", direction="both").status_code == 200
    assert roads_on_board(world, "closed") == NORTH
    shown = world.incident(incident)
    assert shown["road"] == "North Road" and {s["road"] for s in shown["segments"]} == {"North Road"}
    assert shown["chosen"] == {"road": "North Road", "direction": "both"}


def test_one_direction_only_and_it_survives_a_restart_and_a_reopening(world, tmp_path):
    incident = undirected(world)
    assert decide(world, incident, road="Main Road", direction="W").status_code == 200
    assert roads_on_board(world, "closed") == {"B-A", "C-B"}
    again = Service(Fictional(), Store(tmp_path / "raahi.db"), world.clock)
    net = again.env.engine.router.net
    assert {f"{net.edges[i].u}-{net.edges[i].v}" for i, (s, *_) in again.env.engine.board.state().items()
            if s == "closed"} == {"B-A", "C-B"}
    assert decide(world, incident, "reopen").status_code == 200
    assert roads_on_board(world, "closed") == set() and world.incident(incident)["chosen"] is None


def test_partly_blocked_slows_only_what_was_chosen(world):
    incident = undirected(world)
    assert decide(world, incident, "partial", road="Main Road", direction="E").status_code == 200
    assert roads_on_board(world, "partial") == {"A-B", "B-C"}
    assert set(world.service.env.engine.delays[incident]["edges"]) == {
        i for i, e in enumerate(world.service.env.engine.router.net.edges) if f"{e.u}-{e.v}" in {"A-B", "B-C"}}


def test_the_app_can_ask_which_road_a_point_ahead_is_on(world):
    def at(x, y, direction):
        reply = world.get("driver1", f"/reports/roads_at?lat={latlon((x, y))['lat']}&lon={latlon((x, y))['lon']}"
                          f"&direction={direction}")
        assert reply.status_code == 200, reply.text
        return reply.json()["roads"]

    assert at(750, 0, "E") == ["Main Road"]
    assert at(500, 150, "N") == ["North Road"]
    assert set(at(500, 0, "unknown")) == {"Main Road", "North Road"}
    assert at(750, 150, "E") == []
