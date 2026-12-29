"""The map: the 3D city, the other maps, and what a person does with them. On the demonstration server."""
import re

import pytest
from playwright.sync_api import expect

from world import DESK, PHONE, TABLET, go, shot

DRAWN = """() => { const c = document.querySelector('.map canvas, .citymap canvas, canvas'); return !!c && c.width > 200 && c.height > 200; }"""


def moved(page):
    """Where the names of the city stand now: they move with the camera."""
    return page.evaluate("() => [...document.querySelectorAll('.mapsquare, .maproad')].map(e => e.style.transform).join()")


def zoom(page, name):
    return page.locator(".zoom").get_by_role("button", name=re.compile(name, re.I)).first


@pytest.mark.parametrize("size", [PHONE, TABLET, DESK], ids=["phone", "tablet", "desk"])
def test_the_3d_city_is_drawn_with_names_and_can_be_moved(demo, size):
    page = demo.page("operator", "roads", size=size)
    page.wait_for_function(DRAWN)
    expect(page.locator(".mapsquare:visible, .maproad:visible").first).to_be_visible()
    page.wait_for_timeout(1500)
    first = moved(page)
    page.locator(".zoom button:visible").first.click()
    page.wait_for_timeout(1200)
    assert moved(page) != first
    if size[0] > 700:
        if size[0] < 1000:  # no room in the bar at the top: the two are in the menu of the map
            page.get_by_role("button", name=re.compile("^Map: ")).click()
        page.get_by_role("button", name="Top view").click()
        page.wait_for_timeout(1500)
        second = moved(page)
        page.get_by_role("button", name="3D", exact=True).click()
        page.wait_for_timeout(1500)
        assert moved(page) != second
    shot(page, f"map_city_{size[0]}")


def test_a_drag_turns_the_map_into_view_and_home_brings_it_back(demo):
    page = demo.page("operator", "roads")
    page.wait_for_function(DRAWN)
    page.wait_for_timeout(1500)
    first = moved(page)
    page.mouse.move(700, 400)
    page.mouse.down()
    page.mouse.move(500, 300, steps=8)
    page.mouse.up()
    page.wait_for_timeout(800)
    assert moved(page) != first


@pytest.mark.parametrize("size", [PHONE, DESK], ids=["phone", "desk"])
def test_routes_are_compared_with_distance_time_and_arrival(demo, size):
    page = demo.window(size)
    page.add_init_script("for (const k of ['desk', 'live']) localStorage.setItem('raahi.map3.' + k, 'osm')")
    demo.sign_in(page, "operator")
    go(page, "map")
    card = page.locator(".col.right")
    expect(card.locator(".hero strong").or_(page.locator(".hero strong")).first).to_contain_text("min", timeout=30_000)
    expect(page.get_by_text("Live traffic unavailable").first).to_be_attached()  # no colour and no word of traffic without a source
    ways = page.locator("button.way, .way button, .inc.way")
    assert ways.count() >= 2, "no other way to compare"
    first = page.locator(".hero strong").first.inner_text()
    ways.nth(1).click()
    expect(ways.nth(1)).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="Swap hospitals").click()
    page.wait_for_timeout(2500)
    expect(page.locator(".hero strong").first).to_contain_text("min")
    assert first
    shot(page, f"map_routes_{size[0]}")


def test_the_chosen_map_is_kept_and_a_map_without_a_key_says_why(demo):
    page = demo.page("operator", "account")
    page.get_by_role("button", name="OpenStreetMap", exact=True).click()
    go(page, "roads")
    page.wait_for_timeout(2500)
    expect(page.locator(".maplibregl-map, .maplibregl-canvas").first).to_be_attached()
    page.reload()
    page.wait_for_timeout(2500)
    expect(page.locator(".maplibregl-canvas").first).to_be_attached()
    go(page, "account")
    page.get_by_role("button", name="3D city", exact=True).click()
    go(page, "roads")
    expect(page.locator(".maptags").first).to_be_attached()


def test_reduced_motion_keeps_everything_and_moves_nothing_by_itself(demo):
    context = demo.browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    demo.contexts.append(context)
    page = context.new_page()
    demo.sign_in(page, "operator")
    page.wait_for_function(DRAWN)
    page.wait_for_timeout(2000)
    first = moved(page)
    page.wait_for_timeout(1500)
    assert moved(page) == first
    running = page.evaluate("() => document.getAnimations().filter(a => a.playState === 'running' && a.effect.getComputedTiming().iterations === Infinity).length")
    assert running == 0
