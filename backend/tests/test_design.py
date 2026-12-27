"""Design round 1: the data the new screens need. Expected results written before the code.

FICTIONAL map as in test_api.py: main road A-B-C-D (500 m steps, "Main Road"), north loop B-E-F-C ("North Road"),
all 36 km/h, so the loop costs 60 s more than B-C.
"""
import sys
from pathlib import Path

from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_api import latlon, roads, world  # noqa: E402, F401
from test_fixround import gate, mark  # noqa: E402


def changed(state):
    (alert,) = [a for a in state["alerts"] if a["kind"] == "route_changed"]
    return alert


# ---- what changed, and why ---------------------------------------------------

def test_a_reroute_says_which_road_closed_and_how_much_longer(world):
    trip = world.trip()
    world.closed_report(road="B-C", where=(750, 0))
    alert = changed(world.state(trip["id"]))
    assert (alert["cause"], alert["road"]) == ("closed", "Main Road")
    assert 55 <= alert["delta_s"] <= 65


def test_the_reason_stays_with_that_route_version_while_driving(world):
    trip = world.trip()
    world.closed_report(road="B-C", where=(750, 0))
    for x in (10, 20, 30):
        state = world.at(trip["id"], x)
    assert changed(state)["road"] == "Main Road" and 55 <= changed(state)["delta_s"] <= 65


def test_a_reroute_round_a_locked_gate_says_so(world):
    engine = world.service.env.engine
    engine.set_gates([gate(engine, "BC")])
    engine.cfg = {**engine.cfg, "gates": {"max_added_s": 0}}
    trip = world.trip()
    assert roads(trip) == "ABCD"
    assert mark(world, "locked").status_code == 200
    alert = changed(world.state(trip["id"]))
    assert alert["cause"] == "locked_gate" and alert["road"] == "road BC" and 55 <= alert["delta_s"] <= 65


def test_no_reason_or_time_is_given_when_neither_is_known(world):
    trip = world.trip()
    for x in (0, 20, 40):
        world.at(trip["id"], x)
    # leaves the route northwards at B
    for y in (40, 80, 120, 160):
        state = world.at(trip["id"], 500, y)
    alert = changed(state)
    assert alert.get("cause") is None and alert.get("delta_s") is None and alert.get("road") is None


# ---- the section an operator is about to close -------------------------------

def test_the_section_says_from_where_to_where_how_long_and_who_is_affected(world):
    world.trip()
    incident = world.report(road="B-C", where=(750, 0), direction="E")["incident_id"]
    section = world.incident(incident)["section"]
    assert section["from"] == "North Road" and section["to"] == "North Road"
    assert section["length_m"] == 500 and section["trips"] == 1 and section["two_way"] is False
    (arrow,) = section["arrows"]
    assert 89 <= arrow["bearing"] <= 91


def test_the_other_direction_is_the_other_way_round(world):
    world.trip()
    incident = world.report(road="C-B", where=(750, 0), direction="W")["incident_id"]
    section = world.incident(incident)["section"]
    assert 269 <= section["arrows"][0]["bearing"] <= 271 and section["trips"] == 0


def test_a_junction_with_no_other_named_road_is_not_given_a_name(world):
    incident = world.report(road="C-D", where=(1250, 0), direction="E")["incident_id"]
    section = world.incident(incident)["section"]
    assert section["from"] == "North Road" and section["to"] is None


# ---- ambulances on the operator's map ----------------------------------------

def test_an_operator_sees_active_ambulances_and_a_driver_does_not(world):
    trip = world.trip()
    world.at(trip["id"], 10)
    (seen,) = world.get("op1", "/ops/trips").json()["trips"]
    assert seen["driver"] == "driver1" and seen["position"] and len(seen["coords"]) >= 2
    assert world.get("driver2", "/ops/trips").status_code == 403
    world.post("driver1", f"/trips/{trip['id']}/end")
    assert world.get("op1", "/ops/trips").json()["trips"] == []


# ---- nearest hospitals -------------------------------------------------------

def test_hospitals_are_listed_nearest_first_with_road_distance_and_time(world):
    env = world.service.env
    env.hospitals = lambda: [{"name": "Far Hospital", **latlon("D")}, {"name": "Near Clinic", **latlon("B")}]
    listed = world.get("driver1", f"/hospitals?lat={latlon('A')['lat']}&lon={latlon('A')['lon']}").json()["hospitals"]
    assert [h["name"] for h in listed] == ["Near Clinic", "Far Hospital"]
    assert [h["kind"] for h in listed] == ["clinic", "hospital"]
    assert listed[0]["metres"] == 500 and listed[0]["eta_s"] == 50
    assert listed[1]["metres"] == 1500 and listed[1]["straight_m"] == 1500


def test_hospitals_without_a_position_are_as_before(world):
    (only,) = world.get("driver1", "/hospitals").json()["hospitals"]
    assert only["name"] == "Fictional Hospital" and "metres" not in only
