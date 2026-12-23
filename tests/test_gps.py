"""GPS loss: a route from the last known position for a short while, then none. Written before the code.

FICTIONAL map as in test_api.py: main road A-B-C-D (500 m steps), north loop B-E-F-C.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_api import latlon, roads, world  # noqa: E402, F401


def lose(world, trip_id, seq=50):
    world.seq = seq
    return world.post("driver1", f"/trips/{trip_id}/location", {"gps_lost": True, "seq": seq}).json()


def alert(state, kind):
    return next((a for a in state["alerts"] if a["kind"] == kind), None)


def start(world):
    trip = world.trip()
    world.at(trip["id"], 200)
    return trip["id"]


def test_a_closure_within_a_minute_gets_a_route_from_the_last_known_position(world):
    trip = start(world)
    lose(world, trip)
    world.closed_report()
    state = world.state(trip)
    assert roads(state) == "ABEFCD" and state["gps_ok"] is False
    assert state["from_last_known"] is True and alert(state, "route_changed")["last_known"] is True
    assert alert(state, "no_route") is None


def test_that_route_is_withdrawn_when_gps_has_been_lost_for_a_minute(world):
    trip = start(world)
    lose(world, trip)
    world.closed_report()
    world.clock.tick(61)
    state = world.state(trip)
    world.service.sync()
    state = world.state(trip)
    assert state["route"] is None and alert(state, "no_route")["withdrawn"] is True
    assert state["from_last_known"] is False


def test_a_closure_after_a_minute_withdraws_at_once(world):
    trip = start(world)
    lose(world, trip)
    world.clock.tick(61)
    world.closed_report()
    state = world.state(trip)
    assert state["route"] is None and alert(state, "no_route")["withdrawn"] is True


def test_the_minute_is_counted_from_the_first_loss_not_the_latest_message(world):
    trip = start(world)
    lose(world, trip)
    for seq in range(51, 57):
        world.clock.tick(10)
        lose(world, trip, seq)
    world.closed_report()
    assert world.state(trip)["route"] is None


def test_gps_returning_recalculates_and_drops_the_mark(world):
    trip = start(world)
    lose(world, trip)
    world.closed_report()
    world.seq = 60
    back = world.at(trip, 300)
    assert back["gps_ok"] and back["from_last_known"] is False and roads(back) == "ABEFCD"


def test_an_untouched_route_is_not_marked_and_not_withdrawn(world):
    trip = start(world)
    lose(world, trip)
    world.clock.tick(300)
    world.service.sync()
    state = world.state(trip)
    assert roads(state) == "ABCD" and state["from_last_known"] is False


def test_the_age_of_the_position_is_given_to_driver_and_operator(world):
    trip = start(world)
    world.clock.tick(12)
    assert world.state(trip)["position_age_s"] == 12
    lose(world, trip)  # a loss message carries no position: the age goes on counting
    (car,) = world.get("op1", "/ops/trips").json()["trips"]
    assert car["age_s"] >= 13 and car["gps_ok"] is False


def test_the_heading_is_passed_on_to_the_operator(world):
    trip = world.trip()["id"]
    world.seq = 1
    reply = world.post("driver1", f"/trips/{trip}/location", {**latlon((200, 0)), "seq": 2, "heading": 90})
    assert reply.status_code == 200
    (car,) = world.get("op1", "/ops/trips").json()["trips"]
    assert car["position"]["heading"] == 90
