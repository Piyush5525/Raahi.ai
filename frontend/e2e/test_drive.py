"""Guided drives of a SIMULATED ambulance on the demonstration server: the way, its changes, the warnings and the voice.

The practice drive is moved by the screen and decided by the server, as a real one would be: what the driver sees here is
what the backend said.
"""
import time
from pathlib import Path

import pytest
from playwright.sync_api import expect

from world import COMPASS, DESK, PHONE, SMALL, choose_ends, phase, said, shot, spoken, start_drive, version, warning


READABLE = (Path(__file__).parent / "readable.js").read_text(encoding="utf-8")


def nothing_covered(page):
    """Signs and bars do not lie over each other once the map has come to rest."""
    under = lambda: [f for f in page.evaluate(READABLE)[1] if f.startswith(("sign under", "overlap"))]
    if under():
        page.wait_for_timeout(1500)
    assert not under()


def figure(page, name):
    return page.locator(f"[data-figure={name}]")


# ---- the way ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("size", [PHONE, DESK], ids=["phone", "desk"])
def test_a_whole_drive_from_the_preview_to_the_arrival(demo, size):
    page = demo.practice(go_on=False, size=size)
    expect(page.get_by_text("Estimate, not validated for ambulances")).to_be_visible()
    expect(page.locator("section.practice .tag.sim")).to_have_text("SIMULATED")
    route = demo.trip()["route"]
    expect(figure(page, "time")).to_have_text(f"{max(1, round(route['eta_s'] / 60))} min")
    expect(figure(page, "far")).to_have_text(f"{route['metres'] / 1000:.1f} km")
    shot(page, f"drive_preview_{size[0]}")
    start_drive(page, speed=10)
    version(page, 1)
    first = demo.trip()["position"]
    expect(page.locator(".turnbar")).to_be_visible()
    nothing_covered(page)
    shot(page, f"drive_on_the_way_{size[0]}")
    page.wait_for_timeout(3000)
    assert demo.trip()["position"] != first, "the ambulance does not move"
    phase(page, "ended", timeout=240_000)
    assert spoken(page, "New route") == 0 and spoken(page, "Drive ended") == 1


def test_the_first_turn_is_that_of_the_server(demo):
    page = demo.practice(go_on=False)
    turn = next(t for t in demo.trip()["route"]["turns"] if t["road"])
    start_drive(page)
    expect(page.locator(".turnbar")).to_contain_text(turn["road"])


def test_a_preview_survives_a_reload_and_does_not_start_to_drive(demo):
    page = demo.practice(go_on=False)
    before = demo.trip()["id"]
    page.reload()
    phase(page, "preview")
    page.wait_for_timeout(1500)
    assert demo.trip()["id"] == before and demo.trip()["position"] is None


def test_ending_a_drive_needs_a_second_tap(demo):
    page = demo.practice()
    page.get_by_role("button", name="End the drive", exact=True).click()
    page.get_by_role("button", name="Keep driving").click()
    page.wait_for_timeout(1000)
    phase(page, "drive")
    page.get_by_role("button", name="End the drive", exact=True).click()
    page.get_by_role("button", name="Yes, end it").click()
    phase(page, "ended")
    assert not [r for r in demo.service.trips.values() if r["status"] == "active"]


def test_pause_and_go_on(demo):
    page = demo.practice(speed=5)
    page.wait_for_timeout(2000)
    page.get_by_role("button", name="Pause", exact=True).click()
    page.wait_for_timeout(1500)
    still = demo.trip()["position"]
    page.wait_for_timeout(2500)
    now = demo.trip()["position"]
    assert (still["lat"], still["lon"]) == (now["lat"], now["lon"])
    page.get_by_role("button", name="Go on", exact=True).click()
    page.wait_for_timeout(2500)
    later = demo.trip()["position"]
    assert (later["lat"], later["lon"]) != (now["lat"], now["lon"])


@pytest.mark.parametrize("size", [PHONE, SMALL], ids=["phone", "small"])
def test_the_ambulance_stays_in_view_and_the_turn_covers_no_button(demo, size):
    page = demo.practice(size=size, speed=5)
    page.wait_for_timeout(5000)
    bar = page.locator(".turnbar").bounding_box()
    assert bar["x"] >= 0 and bar["x"] + bar["width"] <= size[0]
    for b in page.locator(".topbar button:visible").all():
        box = b.bounding_box()
        assert box["y"] + box["height"] <= bar["y"] + 1, "the next turn lies over the bar"
    sign = page.locator(".mapchip.on").first.bounding_box()
    sheet = page.locator(".cols").bounding_box()
    assert sign and 0 <= sign["x"] and sign["x"] + sign["width"] <= size[0] and sign["y"] < sheet["y"] + sheet["height"]


# ---- a report and a closure ------------------------------------------------------------------------------------------

def test_one_report_only_warns(demo):
    page = demo.practice()
    before = demo.trip()["route"]["coords"]
    demo.report(*demo.route_point(0.5), passability="closed")
    expect(warning(page, "warning")).to_contain_text("Accident reported ahead")
    expect(warning(page, "warning")).to_contain_text("Not confirmed yet")
    said(page, "reported ahead")
    page.wait_for_timeout(3000)
    version(page, 1)
    assert demo.trip()["route"]["coords"] == before and spoken(page, "reported ahead") == 1


def test_a_confirmed_closure_ahead_changes_the_way_once_and_says_why(demo):
    page = demo.practice()
    incident = demo.close_road()
    version(page, 2)
    expect(warning(page, "route_changed")).to_contain_text("closed ahead")
    said(page, "is closed ahead. New route")
    assert not demo.uses_closed() and demo.trip()["closed"]
    shot(page, "drive_closure")
    page.wait_for_timeout(4000)
    assert spoken(page, "New route") == 1
    # the same closure once more, from a second person: nothing new for the driver
    demo.report(*demo.route_point(0.4), passability="unsure", user="driver3")
    assert demo.ask("operator", "GET", f"/incidents/{incident}")["road_state"] == "closed"
    page.wait_for_timeout(2500)
    assert spoken(page, "is closed ahead") == 1


def test_a_closure_behind_the_ambulance_changes_nothing(demo):
    page = demo.practice(speed=10)
    lat, lon, heading = demo.route_point(0.02)
    behind, _ = demo.env.segments(lat, lon, heading)
    trip = demo.record()["trip"]
    deadline = time.time() + 60
    while not (trip.driven and trip.at > 0 and not set(trip.ahead()[0]) & set(behind)):
        assert time.time() < deadline, "the ambulance did not get past the first segment"
        page.wait_for_timeout(400)
    incident = demo.report(lat, lon, heading)
    assert demo.decide(incident, "close").status_code == 200
    page.wait_for_timeout(3000)
    version(page, 1)
    expect(warning(page, "warning")).to_have_count(0)
    assert spoken(page, "New route") == 0


def test_a_closure_on_the_opposite_side_changes_nothing(demo):
    page = demo.practice()
    on_route = set(demo.record()["trip"].route.path)
    for fraction in [x / 20 for x in range(3, 19)]:
        lat, lon, heading = demo.route_point(fraction)
        opposite = COMPASS[(COMPASS.index(heading) + 4) % 8]
        edges, _ = demo.env.segments(lat, lon, opposite)
        if edges and not set(edges) & on_route:
            break
    else:
        pytest.fail("no two-way stretch on this route")
    assert demo.decide(demo.report(lat, lon, opposite), "close").status_code == 200
    page.wait_for_timeout(3000)
    version(page, 1)
    assert demo.trip()["closed"] and not demo.uses_closed() and spoken(page, "New route") == 0


def test_no_way_is_left_and_then_a_road_is_opened_again(demo):
    page = demo.practice()
    found = demo.close_every_way_in()
    expect(warning(page, "no_route")).to_be_visible()
    expect(page.locator("[data-figure]")).to_have_count(0)  # no time of an old way stays on the screen
    said(page, "No legal route")
    assert demo.trip()["route"] is None
    shot(page, "drive_no_way")
    for incident in found:
        assert demo.decide(incident, "reopen").status_code == 200
    expect(warning(page, "no_route")).to_have_count(0)
    expect(figure(page, "time")).to_be_visible()
    assert demo.trip()["route"] is not None


# ---- a better way ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("accept", [True, False], ids=["taken", "kept"])
def test_a_detour_is_offered_and_the_driver_decides(demo, accept):
    # SIMULATED long assumed delay, so that the other way is clearly faster; one report only, so it is offered
    demo.env.engine.cfg["reroute"] = {**demo.env.engine.cfg["reroute"], "delay_s": {**demo.env.engine.cfg["reroute"]["delay_s"], "accident": 3600}}
    page = demo.practice()
    demo.report(*demo.route_point(0.5), passability="unsure")
    offer = warning(page, "offer")
    expect(offer).to_contain_text("Another route could save about")
    version(page, 1)  # offered, not taken by itself
    expect(page.locator(".mapway").first).to_be_visible()  # its time stands on the map
    for name in ("Use the new route", "Keep this route"):  # on a phone without scrolling: the driver has a few seconds
        expect(offer.get_by_role("button", name=name)).to_be_in_viewport(ratio=1)
    shot(page, f"drive_offer_{'taken' if accept else 'kept'}")
    offer.get_by_role("button", name="Use the new route" if accept else "Keep this route").click()
    expect(offer).to_have_count(0)
    version(page, 2 if accept else 1)
    page.wait_for_timeout(4000)
    expect(offer).to_have_count(0)


def road_ahead(demo):
    """The longest named road on the way that has not been reached yet."""
    trip, net = demo.record()["trip"], demo.env.engine.router.net
    path, turns = trip.ahead()[0], {t["road"] for t in demo.trip()["route"]["turns"]}
    length = {}
    for i in path[1:]:
        name = net.edges[i].name
        if name in turns and name != net.edges[path[0]].name:
            length[name] = length.get(name, 0) + net.edges[i].length
    return max(length, key=length.get)


def slow_down(page, road, n):
    """n: 0 slow, 1 heavy, 2 clear"""
    box = page.locator(".col.left fieldset select")
    if road:
        box.select_option(road)
    page.locator(".pick.three").first.locator("button").nth(n).click()


def test_heavy_traffic_colours_the_way_red_changes_it_and_the_old_way_can_be_kept(demo):
    demo.quick()
    page = demo.practice(size=DESK)
    expect(page.locator(".traffickey")).to_contain_text("Clear")
    before = demo.trip()["route"]["coords"]
    slow_down(page, road_ahead(demo), 1)
    news = warning(page, "route_changed")
    expect(news).to_contain_text("Heavy traffic ahead. New route saves about")
    expect(news).to_contain_text("Old route")
    said(page, "Heavy traffic ahead. New route saves about")
    assert demo.trip()["route"]["coords"] != before
    shot(page, "drive_heavy_traffic")
    page.wait_for_timeout(5000)
    assert spoken(page, "Heavy traffic ahead") == 1, "the same message was repeated"
    page.get_by_role("button", name="Keep the route I had").click()
    expect(news).to_contain_text("Back on your old route.")
    expect(page.locator(".traffickey")).to_contain_text("Very slow")
    said(page, "Back on your old route.")
    page.wait_for_timeout(6000)
    assert spoken(page, "Heavy traffic ahead") == 1, "changed again after the driver kept the old way"


def test_a_second_person_reports_the_accident_and_the_way_changes(demo):
    demo.quick()
    demo.env.engine.cfg["reroute"] = {**demo.env.engine.cfg["reroute"], "delay_s": {**demo.env.engine.cfg["reroute"]["delay_s"], "accident": 3600}}
    page = demo.practice()
    where = demo.route_point(0.6)
    demo.report(*where, passability="unsure")
    expect(warning(page, "warning")).to_contain_text("Not confirmed yet.")
    page.wait_for_timeout(1500)
    assert demo.record()["trip"].version == 1, "one report must not change the way by itself"
    demo.report(*where, passability="unsure", user="operator")
    expect(warning(page, "route_changed")).to_contain_text("Accident ahead. New route saves about")
    said(page, "Accident ahead. New route saves about")
    expect(warning(page, "offer")).to_have_count(0)


# ---- what a drive can lose ---------------------------------------------------------------------------------------------

def test_a_lost_position_is_said_and_no_place_is_made_up(demo):
    page = demo.practice(speed=5)
    page.wait_for_timeout(3000)
    page.get_by_role("button", name="Lose the GPS").click()
    expect(warning(page, "gps")).to_contain_text("GPS lost")
    said(page, "GPS lost")
    expect(page.locator(".mapchip.old").first).to_be_visible()
    page.wait_for_timeout(1500)
    still = demo.trip()["position"]
    page.wait_for_timeout(3000)
    now = demo.trip()["position"]
    assert (still["lat"], still["lon"]) == (now["lat"], now["lon"]), "a place was made up while the GPS was lost"
    shot(page, "drive_gps_lost")
    page.get_by_role("button", name="Get the GPS back").click()
    expect(warning(page, "gps")).to_have_count(0)


def test_a_cut_connection_is_said_and_the_closure_comes_after_it(demo):
    demo.allow("net::ERR", "WebSocket", "Failed to load resource")
    page = demo.practice()
    demo.wire.cut()
    expect(warning(page, "offline")).to_contain_text("Connection lost")
    said(page, "Connection lost")
    demo.close_road()
    page.wait_for_timeout(2000)
    version(page, 1)
    demo.wire.restore()
    version(page, 2)
    expect(warning(page, "offline")).to_have_count(0)
    assert spoken(page, "New route") == 1 and not demo.uses_closed()


def test_a_drive_goes_on_after_the_server_was_started_again(demo):
    demo.allow("net::ERR", "WebSocket", "Failed to load resource")
    page = demo.practice()
    demo.close_road()
    version(page, 2)
    said(page, "New route")
    before = demo.trip()
    demo.stop_server()
    expect(warning(page, "offline")).to_be_visible()
    demo.start_server_again()
    expect(warning(page, "offline")).to_have_count(0, timeout=40_000)
    page.wait_for_timeout(3000)
    after = demo.trip()
    assert after["id"] == before["id"] and after["route"]["version"] == 2 and not demo.uses_closed()
    assert after["position"] != before["position"], "the drive did not carry on"
    version(page, 2)
    assert spoken(page, "New route") == 1


def test_a_drive_that_the_server_no_longer_knows_shows_no_way(demo):
    demo.allow("Failed to load resource", "WebSocket")
    page = demo.practice()
    demo.ask("driver", "POST", f"/trips/{demo.trip()['id']}/end")
    phase(page, "choose")
    expect(page.locator("[data-figure]")).to_have_count(0)


def test_the_news_of_the_end_alone_is_enough(demo):
    """No place is refused here, because none gets through: only the live line says that the drive is over."""
    page = demo.practice()
    page.route("**/trips/*/location", lambda route: None)
    page.wait_for_timeout(1500)
    demo.ask("driver", "POST", f"/trips/{demo.trip()['id']}/end")
    phase(page, "choose")
    expect(page.locator("[data-figure]")).to_have_count(0)


def test_old_news_that_comes_late_changes_nothing(demo):
    page = demo.practice()
    old = demo.trip()
    demo.close_road()
    version(page, 2)
    late = []
    page.route("**/trips/*/location", lambda r: r.fulfill(json=old) if not late.append(1) and len(late) < 3 else r.continue_())
    page.wait_for_function("() => performance.getEntriesByType('resource').length > 0")
    page.wait_for_timeout(2500)
    assert late, "the old answer was not given"
    version(page, 2)
    page.unroute("**/trips/*/location")


def test_the_same_report_twice_is_one_warning_also_after_a_reload(demo):
    page = demo.practice()
    lat, lon, heading = demo.route_point(0.5)
    body = {"lat": lat, "lon": lon, "type": "accident", "passability": "closed", "direction": heading, "stopped_or_passenger": True, "report_id": "same-report"}
    first, again = (demo.api("driver2").post("/reports", json=body).json()["status"] for _ in range(2))
    assert (first, again) == ("accepted", "duplicate")
    expect(warning(page, "warning")).to_have_count(1)
    said(page, "reported ahead")
    page.reload()
    phase(page, "drive")
    expect(warning(page, "warning")).to_have_count(1)
    page.wait_for_timeout(1500)
    assert spoken(page, "reported ahead") == 0, "said again after a reload"


def test_nothing_is_kept_or_said_after_the_end_of_a_drive(demo):
    page = demo.practice()
    spot = demo.route_point(0.5)
    page.get_by_role("button", name="End the drive", exact=True).click()
    page.get_by_role("button", name="Yes, end it").click()
    phase(page, "ended")
    page.wait_for_timeout(500)
    before = page.evaluate("window.__spoken.length")
    assert demo.api("operator").get("/incidents").status_code == 200
    demo.report(*spot)
    page.wait_for_timeout(2000)
    phase(page, "ended")
    assert page.evaluate("window.__spoken.length") == before
    assert demo.service.store.track_size(next(iter(demo.service.trips))) == 0, "the track of an ended drive is kept"


def test_ending_waits_for_the_place_that_is_on_its_way(demo):
    """A place that arrives after the end would be refused, and the driver would read about a fault that is none."""
    page = demo.practice()
    asked = []
    page.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[1]) if r.method == "POST" and "/trips/" in r.url else None)
    page.route("**/trips/*/location", lambda route: (time.sleep(0.8), route.continue_()))
    page.route("**/trips/*/end", lambda route: (time.sleep(1.5), route.continue_()))
    page.wait_for_timeout(1500)
    page.get_by_role("button", name="End the drive", exact=True).click()
    page.get_by_role("button", name="Yes, end it").click()
    phase(page, "ended")
    page.wait_for_timeout(1500)
    assert asked.count("end") == 1 and asked[-1] == "end", asked
    expect(page.locator(".err")).to_have_count(0)


# ---- a wrong direction, and gates --------------------------------------------------------------------------------------

def test_driving_back_is_noticed_and_said(demo):
    """Against a one-way road the driver is told to stop. Where the road has two directions, the way is planned again from there."""
    page = demo.practice(size=DESK, speed=5)
    page.wait_for_timeout(9000)
    page.locator(".pick.three").last.locator("button").nth(0).click()
    page.get_by_role("button", name="Drive the wrong way").click()
    told = page.locator("[data-warning=wrong-way], [data-warning=route_changed]").first
    expect(told).to_be_visible(timeout=60_000)
    if told.get_attribute("data-warning") == "wrong-way":
        expect(told).to_contain_text("You are moving against a one-way road")
        said(page, "against a one-way road")
        expect(page.locator("[data-figure]")).to_have_count(0)  # no way is shown that starts against the traffic
        shot(page, "drive_wrong_way")
        page.get_by_role("button", name="Drive forward again").click()
        expect(warning(page, "wrong-way")).to_have_count(0, timeout=60_000)
    else:
        said(page, "The route has changed")


def test_a_gate_on_the_way_is_warned_about_and_a_locked_one_is_left_out(demo):
    net_gates = demo.env.engine.gates
    gate_edges = {e for g in net_gates.values() for e in g.edges}
    page = demo.page("driver", "practice", size=PHONE)
    pairs = [(a, b) for a in range(1, 6) for b in range(1, 5)]
    for start, goal in pairs:
        choose_ends(page, start, goal)
        phase(page, "preview")
        if demo.trip()["gates"]:
            break
        page.get_by_role("button", name="Cancel", exact=True).click()
        phase(page, "choose")
    else:
        pytest.skip(f"no way between two hospitals passes one of the {len(gate_edges)} gate roads")
    expect(warning(page, "gate")).to_contain_text("gate that may be locked")
    first = demo.trip()["gates"][0]["id"]
    start_drive(page)
    said(page, "gate that may be locked")
    demo.ask("operator", "POST", f"/gates/{first}/status", json={"state": "locked", "reason": "SIMULATED: guard says locked", "expected_version": 0})
    page.wait_for_timeout(2500)
    route = demo.trip()["route"]
    if route:
        assert not set(demo.record()["trip"].route.path) & set(net_gates[first].edges)
        expect(warning(page, "route_changed")).to_be_visible()
    else:
        expect(warning(page, "locked-gate")).to_contain_text("No confirmed route: locked gate")
    shot(page, "drive_gate")


# ---- Hindi and the voice ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("night", [False, True], ids=["day", "night"])
def test_everything_is_said_and_shown_in_hindi(demo, night):
    demo.quick()
    page = demo.practice(lang="hi", night=night)
    expect(page.locator("html")).to_have_attribute("lang", "hi")
    expect(page.get_by_text("SIMULATED").first).to_be_visible()
    slow_down(page, road_ahead(demo), 1)
    expect(warning(page, "route_changed")).to_contain_text("आगे भारी ट्रैफ़िक")
    said(page, "आगे भारी ट्रैफ़िक")
    assert {s["lang"] for s in page.evaluate("window.__spoken")} == {"hi-IN"}
    expect(figure(page, "time")).to_contain_text("मिनट")
    nothing_covered(page)
    shot(page, f"drive_hindi_{'night' if night else 'day'}")


def test_the_voice_can_be_turned_off(demo):
    page = demo.practice(muted=True)
    demo.close_road()
    version(page, 2)
    page.wait_for_timeout(1500)
    assert page.evaluate("window.__spoken") == []
    page.locator(".mute").first.click()
    demo.close_road(0.6)
    version(page, 3)
    said(page, "New route")
