"""Pictures of every screen at three sizes, by day, by night and in Hindi. Not part of the test run.

    $env:RAAHI_SHOTS = "after"; .venv\\Scripts\\python.exe -m pytest frontend/e2e/screens.py -q
Pictures go to frontend/results/review/round1/<RAAHI_SHOTS>/. Only signed-in screens: no password is ever shown.
The ambulance and every report are SIMULATED.
"""
import os
import re

import pytest
from playwright.sync_api import expect

from test_e2e import ROOT, Demo, Stand, browser, demo, env, pick  # noqa: F401  (fixtures)

OUT = ROOT / "results" / "review" / "round1" / os.environ.get("RAAHI_SHOTS", "after")
SIZES = {"390": (390, 844), "360": (360, 640), "1366": (1366, 768)}
HOSPITAL = "Lajpat Nagar Colony Hospital"


def snap(page, name):
    expect(page.locator("input[type=password]")).to_have_count(0)
    if page.locator(".map").count() and page.locator(".map").first.is_visible():
        expect(page.locator(".map[data-ready=true]").first).to_be_attached()
    page.wait_for_timeout(1200)
    OUT.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(OUT / f"{name}.jpg"), type="jpeg", quality=80)


def choose(page, hospital, start="north"):
    page.select_option("select[name=start]", start)
    page.fill("input[name=search]", hospital)
    page.get_by_role("button", name=hospital).first.click()
    expect(page.locator(".phone")).to_have_attribute("data-screen", "preview")


def begin(page):
    page.locator(".body button.primary").first.click()
    expect(page.locator(".phone")).to_have_attribute("data-screen", "nav")


def close_way_in(demo):
    goal = next(iter(demo.service.trips.values()))["trip"].goal
    net = demo.env.engine.router.net
    for i in net.into[goal]:
        edge = net.edges[i]
        middle = edge.line.interpolate(edge.length / 2)
        lat, lon = demo.env.latlon(middle.x, middle.y)
        found = demo.report(lat, lon, "unknown", road_id=f"{edge.u}-{edge.v}")["incident_id"]
        if demo.api("operator").get(f"/incidents/{found}").json()["road_state"] != "closed":
            assert demo.status(found, "close").status_code == 200


@pytest.mark.parametrize("mode", ["day", "night", "hi"])
@pytest.mark.parametrize("size", list(SIZES))
def test_driver_screens(demo, size, mode):
    lang, theme = ("hi", "day") if mode == "hi" else ("en", mode)
    page = demo.page("/drive/", "driver", SIZES[size], f'{{"speed":1,"lang":"{lang}","theme":"{theme}"}}')
    name = lambda screen: f"driver_{screen}_{size}_{mode}"
    expect(page.locator(".list button").first).to_be_enabled()
    snap(page, name("1_home"))
    choose(page, "AIIMS Emergency")
    snap(page, name("2_preview"))
    begin(page)
    snap(page, name("3_navigation"))
    demo.report(*demo.route_point(0.5))
    expect(page.get_by_test_id("alert-warning")).to_be_visible()
    snap(page, name("4_warning"))
    found = demo.api("operator").get("/incidents").json()["incidents"][0]["id"]
    assert demo.status(found, "close").status_code == 200
    expect(page.get_by_test_id("alert-route_changed")).to_be_visible()
    snap(page, name("5_new_route"))
    close_way_in(demo)
    expect(page.get_by_test_id("alert-no_route")).to_be_visible()
    snap(page, name("6_no_route"))


@pytest.mark.parametrize("mode", ["day", "night", "hi"])
@pytest.mark.parametrize("size", list(SIZES))
def test_locked_gate_screens(demo, size, mode):
    lang, theme = ("hi", "day") if mode == "hi" else ("en", mode)
    page = demo.page("/drive/", "driver", SIZES[size], f'{{"speed":1,"lang":"{lang}","theme":"{theme}"}}')
    choose(page, HOSPITAL, "south")
    gate = demo.trip()["gates"][0]["id"]
    assert demo.api("operator").post(f"/gates/{gate}/status", json={
        "state": "locked", "reason": "SIMULATED: guard says locked", "expected_version": 0}).status_code == 200
    page.reload()
    expect(page.get_by_test_id("alert-no_route")).to_be_visible()
    snap(page, f"driver_7_locked_{size}_{mode}")


def show_gates(ops):
    queue = ops.get_by_role("tab", name="Review queue")
    if queue.is_visible():  # a narrow screen shows one panel at a time
        queue.click()
    tab = ops.get_by_role("tab", name=re.compile("^Gates"))
    if tab.count():
        tab.first.click()


@pytest.mark.parametrize("mode", ["day", "night"])
@pytest.mark.parametrize("size", list(SIZES))
def test_operator_screens(demo, size, mode):
    driver = demo.driver(go=True)
    demo.report(*demo.route_point(0.5))
    ops = demo.operator(size=SIZES[size])
    if mode == "night":
        ops.get_by_role("button", name="Night mode").click()
    expect(ops.get_by_test_id("card")).to_be_visible()
    name = lambda screen: f"ops_{screen}_{size}_{mode}"
    snap(ops, name("1_queue"))
    ops.get_by_test_id("card").click()
    expect(ops.get_by_test_id("evidence")).to_contain_text("Linked reports")
    snap(ops, name("2_evidence"))
    ops.get_by_role("button", name="Closed", exact=True).click()
    pick(ops)
    ops.locator("textarea").fill("SIMULATED: police confirmed")
    snap(ops, name("3_confirm"))
    ops.get_by_role("button", name="Cancel").click()
    # a locked gate that leaves a second driver without a route
    second = demo.page("/drive/", "driver2", (390, 844))
    choose(second, HOSPITAL, "south")
    record = demo.service.trips[list(demo.service.trips)[-1]]
    gate = record["trip"].route and record["trip"].gates_to_pass()[0]
    assert demo.api("operator").post(f"/gates/{gate}/status", json={
        "state": "locked", "reason": "SIMULATED: guard says locked", "expected_version": 0}).status_code == 200
    second.get_by_role("button", name="Cancel").click()
    choose(second, HOSPITAL, "south")
    expect(ops.get_by_test_id("gate-alert")).to_be_visible()
    show_gates(ops)
    ops.get_by_test_id("gate").first.scroll_into_view_if_needed()
    snap(ops, name("4_gates"))
    assert driver


@pytest.mark.parametrize("mode", ["day", "night", "hi"])
@pytest.mark.parametrize("size", list(SIZES))
def test_report_form_screens(demo, size, mode):
    """The form as the AI reader fills it (a stand-in answers, so the pictures do not depend on a model)."""
    lang, theme = ("hi", "day") if mode == "hi" else ("en", mode)
    demo.service.reader = Stand(type="accident", road_words="rajesh pilot", passability="partial", note="bike")
    page = demo.page("/drive/", "driver", SIZES[size], f'{{"speed":1,"lang":"{lang}","theme":"{theme}"}}')
    choose(page, "AIIMS Emergency")
    begin(page)
    page.locator(".row.controls button").nth(1).click()
    page.fill("textarea[name=describe]", "rajesh pilot pe bike accident, ek lane khuli hai")
    page.locator(".helper button").click()
    expect(page.get_by_test_id("ai-filled")).to_be_visible()
    out = ROOT / "results" / "review" / "ai_reader" / "screens"
    out.mkdir(parents=True, exist_ok=True)
    page.wait_for_timeout(500)
    for part, scroll in (("top", 0), ("middle", 0.5), ("bottom", 1)):
        page.evaluate("f => { const b = document.querySelector('.phone .body'); b.scrollTop = f * (b.scrollHeight - b.clientHeight); }", scroll)
        page.screenshot(path=str(out / f"report_{part}_{size}_{mode}.jpg"), type="jpeg", quality=80)
    assert page.evaluate("[...document.querySelectorAll('.phone .body *')].every(e => e.getBoundingClientRect().right <= window.innerWidth + 1)")
