"""Every page of every role on a phone, a small phone, a tablet and a desk, by day and by night: readable, reachable, nothing cut or covered."""
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_roles import TABS
from world import DESK, PHONE, SMALL, TABLET, go, shot

READABLE = (Path(__file__).parent / "readable.js").read_text(encoding="utf-8")
SIZES = {"small": SMALL, "phone": PHONE, "tablet": TABLET, "desk": DESK}


@pytest.fixture(scope="module", autouse=True)
def something_to_see(live):
    """One transfer on the road, one that waits, and a road report. In the throw-away database."""
    if live.ask("dispatcher", "GET", "/api/ambulances")["ambulances"]:
        return
    goal, home = (live.ask(u, "GET", "/api/me")["hospital"] for u in ("receiver", "sender"))
    live.ask("dispatcher", "POST", "/v1/ambulances", 201, json={"plate": "HR26AB1234", "type": "advanced", "equipment": ["stretcher", "oxygen", "monitor"], "driver": "driver"})
    form = {"priority": "critical", "reason": "Chest pain, awake", "needs": ["icu_bed", "oxygen"], "age_group": "adult", "ambulance_type": "advanced", "receiving_hospital": goal["id"],
            "contact_person": "Emergency desk", "staff_confirmed": True}
    first = live.ask("sender", "POST", "/api/cases", 201, json=form)["id"]
    live.ask("sender", "POST", "/api/cases", 201, json={**form, "priority": "stable", "reason": "Fractured wrist"})
    live.ask("receiver", "POST", f"/api/cases/{first}/answer", json={"answer": "accepted"})
    live.ask("dispatcher", "POST", f"/api/cases/{first}/assign", json={"ambulance_id": "HR26AB1234"})
    for step in ("accepted", "started"):
        live.ask("driver", "POST", f"/api/cases/{first}/steps", json={"step": step})
    live.ask("driver", "POST", f"/api/cases/{first}/position", json={"lat": home["lat"] - 0.01, "lon": home["lon"] - 0.01, "accuracy_m": 8})
    live.ask("driver", "POST", "/reports", 201, json={"lat": home["lat"], "lon": home["lon"], "type": "accident", "passability": "partial", "direction": "unknown", "stopped_or_passenger": True})


@pytest.mark.parametrize("night", [False, True], ids=["day", "night"])
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("user", TABS)
def test_every_page_can_be_read_and_used(live, user, size, night):
    page = live.page(user, size=SIZES[size], night=night)
    wrong = {}
    for tab in TABS[user]:
        go(page, tab)
        page.wait_for_timeout(900)
        page.evaluate("document.querySelectorAll('details').forEach(d => { d.open = true; })")
        page.wait_for_timeout(150)
        texts, found = page.evaluate(READABLE)
        assert texts > 3, f"{tab} is empty"
        if any(f.startswith("sign under") for f in found):  # the map moves its signs some times in a second; what is still covered after that is a fault
            page.wait_for_timeout(1500)
            found = page.evaluate(READABLE)[1]
        if found:
            wrong[tab] = found
        shot(page, f"page_{user}_{tab}_{size}_{'night' if night else 'day'}")
    assert not wrong, wrong


def test_the_check_can_fail(live):
    page = live.page("sender", "overview")
    page.evaluate("document.querySelector('h2').insertAdjacentHTML('beforeend', '<p style=\"color:#999;background:#aaa\">faint</p><button></button>')")
    found = page.evaluate(READABLE)[1]
    assert any("faint" in f for f in found) and any("no name" in f for f in found)


def test_with_the_keyboard_alone(live):
    """Signing in, moving between pages and choosing a map, without a mouse. What has the focus is outlined."""
    page = live.window()
    page.goto(live.base)
    page.get_by_label("User name").focus()
    page.keyboard.type("operator")
    page.keyboard.press("Tab")
    page.keyboard.type("pw-of-operator")
    page.keyboard.press("Enter")
    expect(page.locator(".dock")).to_be_visible()

    def tab_to(name):
        for _ in range(80):
            page.keyboard.press("Tab")
            if page.evaluate("n => (document.activeElement.innerText || document.activeElement.getAttribute('aria-label') || '').trim() === n", name):
                return
        raise AssertionError(f"{name} cannot be reached with the keyboard")

    tab_to("Gates")
    outline = page.evaluate("() => { const s = getComputedStyle(document.activeElement); return s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2 || s.boxShadow !== 'none'; }")
    assert outline, "the focus cannot be seen"
    page.keyboard.press("Enter")
    expect(page.locator(".ui")).to_have_attribute("data-page", "gates")
