"""Automatic rerouting by time. FICTIONAL map of test_api.py. Expected results written before the code.

Every road is 36 km/h (10 m/s). A-D direct is 1500 m = 150 s. The loop round B-E-F-C is 2100 m = 210 s.
A check needs a saving of 60 s twice, 30 s apart, then waits 120 s before another change made for time.
"""
from dataclasses import replace
from datetime import timedelta

from route_engine import Speed
from test_api import roads, world  # noqa: F401  (world is a fixture)

HEAVY_BC = {"road_id": "B-C", "level": "heavy"}  # 20 % of normal: B-C takes 250 s, so the loop saves 140 s


def traffic(world, trip, **body):
    reply = world.post("driver1", f"/trips/{trip['id']}/demo-traffic", body)
    assert reply.status_code == 200, reply.text
    return reply.json()


def wait(world, trip, x=100, y=0, seconds=31):
    world.clock.tick(seconds)
    return world.at(trip["id"], x, y)


def alert(state, kind):
    return next((a for a in state["alerts"] if a["kind"] == kind), None)


def start(world, x=100):
    trip = world.trip()
    world.at(trip["id"], x)
    return trip


def buses(world, road_id, kmh, minutes_old=1):
    """A recent bus speed on one road, as the recorder's file would give it."""
    net = world.service.env.engine.router.net
    speed = Speed(kmh, kmh, kmh, "a recent bus")
    found = {i: (speed, world.clock() - timedelta(minutes=minutes_old))
             for i, e in enumerate(net.edges) if f"{e.u}-{e.v}" == road_id}
    world.service.env.recent = lambda: found


def test_heavy_traffic_with_a_faster_route_switches_after_two_checks(world):
    trip = start(world)
    state = traffic(world, trip, **HEAVY_BC)
    assert roads(state) == "ABCD", "one check is not enough"
    state = wait(world, trip)
    assert roads(state) == "ABEFCD" and state["route"]["version"] == 2
    changed = alert(state, "route_changed")
    assert changed["cause"] == "traffic" and changed["keep_old"]
    assert round(changed["old_s"] - changed["new_s"]) == 140
    assert state["route"]["shares"].get("SIMULATED traffic", 0) == 0  # the new route avoids it


def test_heavy_traffic_with_no_faster_route_stays_and_says_so(world):
    trip = start(world)
    traffic(world, trip, road_id="C-D", level="heavy")
    state = wait(world, trip)
    assert roads(state) == "ABCD" and state["route"]["version"] == 1
    assert alert(state, "fastest") and state["offer"] is None
    assert state["route"]["shares"]["SIMULATED traffic"] > 0


def test_a_saving_under_one_minute_does_not_switch(world):
    trip = start(world)
    buses(world, "B-C", 12)  # B-C takes 150 s, so the loop saves 40 s
    state = wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABCD" and alert(state, "fastest")
    assert state["route"]["shares"]["a recent bus"] > 0


def test_an_accident_ahead_confirmed_by_the_operator_switches(world):
    trip = start(world)
    incident = world.report(passability="partial")["incident_id"]
    assert world.decide(incident, "partial").status_code == 200
    wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABEFCD"


def test_an_accident_behind_changes_nothing(world):
    trip = start(world, x=700)
    for user in ("driver2", "driver1"):
        world.report(user=user, road="A-B", passability="unsure", where=(250, 0))
    wait(world, trip, x=700)
    state = wait(world, trip, x=700)
    assert state["route"]["version"] == 1 and state["offer"] is None and alert(state, "warning") is None


def test_an_accident_on_the_opposite_side_changes_nothing(world):
    trip = start(world)
    for user in ("driver2", "driver1"):
        world.report(user=user, road="C-B", direction="W", passability="unsure")
    wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABCD" and state["offer"] is None and alert(state, "warning") is None


def test_a_closure_during_gps_loss_still_gives_a_route(world):
    trip = start(world)
    world.seq += 1
    world.post("driver1", f"/trips/{trip['id']}/location", {"gps_lost": True, "seq": world.seq})
    world.closed_report()
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD" and state["from_last_known"]


def test_one_report_warns_and_offers_and_does_not_switch_by_itself(world):
    trip = start(world)
    world.report(passability="unsure")
    state = wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABCD" and state["route"]["version"] == 1
    assert alert(state, "warning")["type"] == "accident" and state["offer"]["saving_s"] == 180
    reply = world.post("driver1", f"/trips/{trip['id']}/detour", {"offer_id": state["offer"]["id"], "accept": True})
    assert reply.status_code == 200 and roads(reply.json()) == "ABEFCD"
    for _ in range(5):
        state = wait(world, trip)
    assert roads(state) == "ABEFCD", "an accepted offer must not be undone by the next check"


def test_two_independent_reports_switch_by_themselves(world):
    trip = start(world)
    world.report(user="driver2", passability="unsure")
    world.report(user="driver1", passability="unsure")
    wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABEFCD" and state["offer"] is None
    assert alert(state, "route_changed")["cause"] == "accident"


def test_one_report_with_live_slow_traffic_switches_by_itself(world):
    trip = start(world)
    buses(world, "B-C", 6)
    world.report(passability="unsure")
    wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABEFCD"


def test_when_traffic_clears_it_goes_back_but_not_before_two_minutes(world):
    trip = start(world)
    traffic(world, trip, **HEAVY_BC)
    assert roads(wait(world, trip)) == "ABEFCD"
    traffic(world, trip, level="clear")
    assert roads(wait(world, trip)) == "ABEFCD", "too soon after the last change"
    wait(world, trip, seconds=61)
    state = wait(world, trip)
    assert roads(state) == "ABCD"


def test_old_traffic_data_is_not_used(world):
    buses(world, "B-C", 3, minutes_old=20)
    trip = start(world)
    wait(world, trip)
    state = wait(world, trip)
    assert roads(state) == "ABCD" and "a recent bus" not in state["route"]["shares"]


def test_with_no_traffic_data_nothing_changes(world):
    trip = start(world)
    for _ in range(10):
        state = wait(world, trip)
    assert state["route"]["version"] == 1 and set(state["route"]["shares"]) == {"d assumption"}
    assert alert(state, "fastest") is None


def test_ten_minutes_of_changing_traffic_does_not_flip_flop(world):
    trip = start(world)
    versions = set()
    for n in range(20):  # heavy, clear, heavy, ... every 30 s
        traffic(world, trip, **(HEAVY_BC if n % 2 == 0 else {"level": "clear"}))
        versions.add(wait(world, trip, seconds=29)["route"]["version"])
    assert max(versions) - 1 <= 5


def test_no_u_turn_to_escape_traffic(world):
    trip = start(world, x=700)  # past B: the only other way would be to turn round
    traffic(world, trip, **HEAVY_BC)
    wait(world, trip, x=700)
    state = wait(world, trip, x=700)
    assert roads(state) == "ABCD" and state["route"]["version"] == 1 and alert(state, "fastest")


def test_no_reroute_in_the_last_metres_before_a_turn(world):
    trip = start(world, x=480)  # 20 m before the turn to the loop
    traffic(world, trip, **HEAVY_BC)
    wait(world, trip, x=480)
    state = wait(world, trip, x=480)
    assert state["route"]["version"] == 1


def test_a_closure_does_not_wait_for_the_two_minutes(world):
    trip = start(world)
    traffic(world, trip, **HEAVY_BC)
    assert roads(wait(world, trip)) == "ABEFCD"
    world.closed_report(road="E-F", where=(750, 300))
    state = world.state(trip["id"])
    assert roads(state) == "ABCD" and alert(state, "route_changed")["cause"] == "closed"
    assert not alert(state, "route_changed").get("keep_old")


def test_keep_old_route_goes_back_and_is_not_switched_again(world):
    trip = start(world)
    traffic(world, trip, **HEAVY_BC)
    wait(world, trip)
    reply = world.post("driver1", f"/trips/{trip['id']}/keep")
    assert reply.status_code == 200 and roads(reply.json()) == "ABCD"
    for _ in range(8):
        state = wait(world, trip)
    assert roads(state) == "ABCD"
    assert world.post("driver1", f"/trips/{trip['id']}/keep").status_code == 409


def test_every_decision_is_logged_with_its_reason_and_both_times(world):
    trip = start(world)
    traffic(world, trip, **HEAVY_BC)
    wait(world, trip)
    logged = [p for kind, p in world.store.events() if kind == "reroute"]
    assert logged[-1]["kind"] == "switched" and logged[-1]["cause"] == "traffic"
    assert logged[-1]["old_s"] > logged[-1]["new_s"] and logged[-1]["trip_id"] == trip["id"]


def test_slow_traffic_on_the_new_route_does_not_hide_why_it_changed(world):
    trip = start(world)
    traffic(world, trip, **HEAVY_BC)
    wait(world, trip)
    traffic(world, trip, road_id="E-F", level="slow")  # on the new route: B-E-F-C now 260 s, direct still 390 s
    state = wait(world, trip)
    changed = alert(state, "route_changed")
    assert roads(state) == "ABEFCD" and changed["cause"] == "traffic" and changed["keep_old"]
    assert alert(state, "fastest")["road"] == "North Road"
