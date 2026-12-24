"""Rerouting by time on the real pilot map, checked on the screen AND in the spoken words. SIMULATED traffic.

The thresholds are shortened or the simulated slowdown made severe so that a test takes seconds; every such
change is set here and undone afterwards.
"""
import re

import pytest
from playwright.sync_api import expect

from test_e2e import browser, demo, demo_controls, env, spoken  # noqa: F401  (fixtures and helpers)


def quick(demo, heavy=0.2):
    """Checks every 2 s. 0.2 is the demo's own share of normal speed for SIMULATED heavy traffic."""
    demo.env.engine.cfg["reroute"] = {**demo.env.engine.cfg["reroute"], "check_s": 2}
    demo.service.traffic.cfg = {**demo.service.traffic.cfg,
                                "simulated_share": {**demo.service.traffic.cfg["simulated_share"], "heavy": heavy}}


def record(demo):
    return next(iter(demo.service.trips.values()))


def road_ahead(demo):
    """The longest named road on the route that has not been reached yet."""
    trip, net = record(demo)["trip"], demo.env.engine.router.net
    path = trip.ahead()[0]
    here = net.edges[path[0]].name
    metres = {}
    for i in path[1:]:
        if net.edges[i].name and net.edges[i].name != here:
            metres[net.edges[i].name] = metres.get(net.edges[i].name, 0) + net.edges[i].length
    return max(metres, key=metres.get)


def choose(page, road, level):
    demo_controls(page)
    page.get_by_label("Road", exact=True).select_option(road)
    page.get_by_role("button", name=level, exact=True).click()


def said(page, words):
    page.wait_for_function("w => window.__spoken.some(s => s.includes(w))", arg=words)


def test_heavy_traffic_reroutes_says_so_and_the_old_route_can_be_kept(demo):
    quick(demo)
    page = demo.driver()
    page.wait_for_timeout(1500)
    road = road_ahead(demo)
    before = demo.trip()["route"]["coords"]
    choose(page, road, "Heavy")
    changed = page.get_by_test_id("alert-route_changed")
    expect(changed).to_contain_text("Heavy traffic ahead. New route saves about", timeout=15000)
    expect(page.get_by_test_id("times")).to_contain_text("Old route")
    said(page, "Heavy traffic ahead. New route saves about")
    saving_matches_the_two_times(changed)
    assert demo.trip()["route"]["coords"] != before
    demo.shot(page, "44_traffic_reroute")
    page.wait_for_timeout(5000)
    assert spoken(page, "Heavy traffic ahead") == 1, "the same message was repeated"
    page.get_by_role("button", name="Keep old route").click()
    expect(changed).to_have_text("Back on your old route.")
    said(page, "Back on your old route.")
    page.wait_for_timeout(6000)
    assert spoken(page, "Heavy traffic ahead") == 1, "switched again after the driver kept the old route"


def test_traffic_that_costs_little_says_this_is_still_the_fastest(demo):
    quick(demo, heavy=0.55)
    page = demo.driver()
    page.wait_for_timeout(1500)
    trip, net = record(demo)["trip"], demo.env.engine.router.net
    last = next(net.edges[i].name for i in reversed(trip.ahead()[0]) if net.edges[i].name)
    choose(page, last, "Heavy")
    still = "Traffic ahead, but this is still the fastest route."
    expect(page.get_by_test_id("alert-fastest")).to_have_text(still, timeout=15000)
    expect(page.get_by_test_id("times")).to_contain_text("This route:")
    said(page, still)
    page.wait_for_timeout(5000)
    assert spoken(page, still) == 1 and record(demo)["trip"].version == 1
    demo.shot(page, "45_still_fastest")


def test_an_accident_is_announced_then_reroutes_when_a_second_person_reports_it(demo):
    quick(demo)
    page = demo.driver()
    page.wait_for_timeout(1500)
    where = demo.route_point(0.6)
    demo.report(*where, passability="unsure")
    warning = page.get_by_test_id("alert-warning")
    expect(warning).to_contain_text("Accident reported ahead on")
    expect(warning).to_contain_text("Not confirmed yet.")
    said(page, "Accident reported ahead on")
    expect(page.get_by_test_id("offer")).to_be_visible()
    assert record(demo)["trip"].version == 1, "one report must not change the route by itself"
    demo.report(*where, passability="unsure", user="operator")
    changed = page.get_by_test_id("alert-route_changed")
    expect(changed).to_contain_text("Accident ahead. New route saves about", timeout=15000)
    said(page, "Accident ahead. New route saves about")
    saving_matches_the_two_times(changed)
    expect(page.get_by_test_id("offer")).to_have_count(0)
    demo.shot(page, "46_accident_reroute")


def saving_matches_the_two_times(banner):
    text = banner.inner_text() + " / " + banner.page.get_by_test_id("times").inner_text()
    saved = re.search(r"saves about (\d+) minute", text)
    old, new = (int(n) for n in re.search(r"Old route (\d+) min.*new route (\d+) min", text, re.S).groups())
    assert int(saved.group(1)) == max(1, old - new), text


@pytest.mark.parametrize("night", [False, True], ids=["day", "night"])
def test_hindi_reroute_is_shown_and_spoken(demo, night):
    quick(demo)
    page = demo.driver()
    page.evaluate("night => localStorage.setItem('raahi.prefs', JSON.stringify({lang: 'hi', speed: 1, "
                  "theme: night ? 'night' : 'day'}))", night)
    page.reload()
    expect(page.locator(".phone")).to_have_attribute("data-screen", "nav")
    page.wait_for_timeout(1500)
    page.locator(".demo summary").click()
    page.get_by_label("सड़क", exact=True).select_option(road_ahead(demo))
    page.get_by_role("button", name="भारी", exact=True).click()
    expect(page.get_by_test_id("alert-route_changed")).to_contain_text("आगे भारी ट्रैफ़िक", timeout=15000)
    said(page, "आगे भारी ट्रैफ़िक")
    page.locator(".demo summary").click()
    demo.shot(page, f"47_reroute_hi_{'night' if night else 'day'}")


# ---- design round 2 ---------------------------------------------------------------------------------------------

def test_home_puts_main_hospitals_first_and_a_doubtful_entry_cannot_be_chosen(demo):
    page = demo.page("/drive/", "driver", (390, 844))
    expect(page.locator(".list button").first).to_contain_text("AIIMS Emergency")
    expect(page.get_by_text("Main hospitals")).to_be_visible()
    page.fill("input[name=search]", "Jayprakash Infotech")
    expect(page.get_by_role("button", name="Jayprakash Infotech", exact=True)).to_be_disabled()
    expect(page.get_by_text("Cannot be chosen until checked")).to_be_visible()


@pytest.mark.parametrize("size", [(390, 844), (360, 640)], ids=["phone", "small"])
def test_a_route_change_shows_ambulance_closure_and_hospital_clear_of_the_bars(demo, size):
    page = demo.driver()
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.wait_for_timeout(2000)
    incident = demo.report(*demo.route_point(0.5))["incident_id"]
    assert demo.status(incident, "close").status_code == 200
    expect(page.get_by_test_id("alert-route_changed")).to_be_visible()
    page.wait_for_timeout(1200)
    stage = page.locator(".stage .map").bounding_box()
    bars = page.locator(".over-top").bounding_box()
    for kind in ("ambulance", "closure", "goal"):
        box = page.locator(f".stage .dot.{kind}").first.bounding_box()
        assert stage["x"] <= box["x"] and box["x"] + box["width"] <= stage["x"] + stage["width"], kind
        assert bars["y"] + bars["height"] <= box["y"] + 2 and box["y"] + box["height"] <= stage["y"] + stage["height"], kind
    expect(page.locator(".over-bottom")).to_be_hidden()      # no button lies over the route, the closure or a name
    expect(page.locator(".stage .dot.closure").first).to_have_attribute("data-clear", "yes")   # off the new route
    if size[1] <= 700:  # a small phone gives the map the room of the figures and buttons for these seconds
        seen = stage["y"] + stage["height"] - (bars["y"] + bars["height"])
        assert seen >= 240, f"only {seen:.0f} px of map show the new route"
    assert page.locator(".over-top .banner, .phone > .banner:not(.sim)").count() <= 2
    demo.shot(page, f"48_route_change_all_visible_{size[0]}")
    expect(page.locator(".over-bottom")).to_be_visible(timeout=15000)    # the buttons come back


def test_hindi_screens_say_minutes_in_hindi(demo):
    page = demo.driver()
    page.evaluate("localStorage.setItem('raahi.prefs', JSON.stringify({lang: 'hi', night: false, muted: false}))")
    page.reload()
    expect(page.get_by_test_id("eta")).to_contain_text("मिनट")
    assert " min" not in page.locator("body").inner_text()


@pytest.mark.parametrize("night", [False, True], ids=["day", "night"])
def test_the_operator_map_shows_the_whole_ambulance_and_the_filters_are_on_one_line(demo, night):
    demo.driver()
    ops = demo.operator()
    if night:
        ops.get_by_role("button", name="Night mode").click()
    ops.wait_for_timeout(2500)
    map_box = ops.locator(".map").bounding_box()
    ambulance = ops.locator(".dot.ambulance").bounding_box()
    assert ambulance["y"] >= map_box["y"] + 4 and ambulance["y"] + ambulance["height"] <= map_box["y"] + map_box["height"]
    tops = {round(b.bounding_box()["y"]) for b in ops.locator(".filters button").all()}
    assert len(tops) == 1, "the filters wrap onto more than one line"
    assert ops.locator(".filters").evaluate("e => e.scrollWidth <= e.clientWidth + 1"), "a filter is cut off"
    expect(ops.get_by_test_id("evidence-hint")).to_be_visible()
    demo.shot(ops, f"49_ops_{'night' if night else 'day'}")
