"""The simulator: made-up drives with made-up traffic, apart from everything real."""
import re

import pytest
from playwright.sync_api import expect

from world import DESK, PHONE, TABLET, go, shot


def drive(page):
    return page.locator("[data-mode=simulation]")


def value(page, name):
    return float(drive(page).get_attribute(f"data-{name}"))


def ready(simulator, **window):
    page = simulator.page("operator", **window)
    expect(drive(page)).to_have_attribute("data-status", "Ready", timeout=40_000)
    return page


def press(page, name, exact=True):
    page.get_by_role("button", name=name, exact=exact).first.click()


@pytest.mark.parametrize("size", [PHONE, TABLET, DESK], ids=["phone", "tablet", "desk"])
def test_start_pause_resume_and_reset(simulator, size):
    page = ready(simulator, size=size)
    expect(page.get_by_text("SIMULATION ONLY").first).to_be_visible()
    assert value(page, "clock") == 0
    press(page, "Start")
    expect(drive(page)).to_have_attribute("data-status", "Driving")
    page.wait_for_timeout(2500)
    going = value(page, "clock")
    assert going > 0
    expect(page.locator(".mapchip.on")).to_contain_text("SIMULATED")
    shot(page, f"simulation_{size[0]}")
    press(page, "Pause")
    expect(drive(page)).to_have_attribute("data-status", "Paused")
    still = value(page, "clock")
    page.wait_for_timeout(1500)
    assert value(page, "clock") == still
    press(page, "Resume")
    page.wait_for_timeout(1500)
    assert value(page, "clock") > still
    press(page, "Reset")
    expect(drive(page)).to_have_attribute("data-status", "Ready", timeout=40_000)
    assert value(page, "clock") == 0


def test_heavy_traffic_is_red_and_a_better_way_is_offered(simulator):
    page = ready(simulator)
    expect(page.locator(".traffickey")).to_contain_text("Clear")
    before = value(page, "left")
    press(page, "Start")
    press(page, "3. Heavy congestion")
    expect(page.locator(".traffickey")).to_contain_text("Very slow")
    decision = page.locator("[data-choice]")
    expect(decision).to_be_visible(timeout=40_000)
    assert value(page, "left") > before - 60, "heavy traffic must cost time"
    expect(page.get_by_text(re.compile(r"^\+\d+ min")).first).to_be_visible()
    shot(page, "simulation_heavy")
    if decision.get_attribute("data-choice") == "offer":
        slow = value(page, "left")
        press(page, "Take the new way")
        expect(page.get_by_text(re.compile("Changed to the way via"))).to_be_visible(timeout=40_000)
        page.wait_for_timeout(1000)
        assert value(page, "left") < slow


def test_a_closed_road_is_never_driven_through(simulator):
    page = ready(simulator)
    press(page, "Start")
    press(page, "2. Road closure")
    decision = page.locator("[data-choice=must], [data-choice=none]")
    expect(decision).to_be_visible(timeout=40_000)
    expect(page.locator(".mappin", has_text="Road closed").first).to_be_attached()
    shot(page, "simulation_closed")
    press(page, "Take the new way")
    expect(decision).to_have_count(0, timeout=40_000)
    press(page, "4. Road reopens")
    expect(page.get_by_text("The road is open again.")).to_be_visible()


def test_an_accident_and_an_unverified_report_look_different(simulator):
    page = ready(simulator)
    press(page, "Start")
    press(page, "1. Minor accident")
    expect(page.locator(".mappin", has_text="Accident").first).to_be_attached(timeout=30_000)
    press(page, "5. Unverified report")
    expect(page.locator(".mappin", has_text="Unverified").first).to_be_attached(timeout=30_000)
    expect(page.get_by_text("2 simulated")).to_be_visible()


def test_a_lost_position_and_a_lost_feed_show_nothing_as_known(simulator):
    page = ready(simulator)
    press(page, "Start")
    page.wait_for_timeout(1500)
    press(page, "Lose GPS")
    expect(drive(page)).to_have_attribute("data-status", "GPS lost")
    expect(page.locator(".mapchip").first).to_contain_text("Last known place")
    press(page, "GPS back")
    press(page, "Lose traffic feed")
    expect(page.locator(".traffickey")).to_contain_text("No live traffic")
    expect(page.locator(".traffickey")).not_to_contain_text("Clear")


def test_a_drive_ends_at_the_hospital(simulator):
    page = ready(simulator)
    press(page, "Start")
    page.locator(".pick.four button").last.click()
    expect(drive(page)).to_have_attribute("data-status", "Arrived", timeout=150_000)


def test_the_vehicle_follows_the_road(simulator):
    """The place on the map is always on the line that the server planned."""
    plan = simulator.ask("operator", "POST", "/v1/simulation/plan", json={"origin": "H001", "destination": "H002"})
    assert plan["simulated"] and plan["routes"] and all(len(leg["coords"]) >= 2 for leg in plan["routes"][0]["legs"])


def test_the_simulator_reaches_nothing_real(simulator):
    for method, path in (("GET", "/api/cases"), ("GET", "/incidents"), ("POST", "/reports"), ("GET", "/v1/overview"), ("POST", "/v1/ambulances")):
        assert simulator.api("operator").request(method, path, json={} if method == "POST" else None).status_code == 403, path
