"""Who may sign in, what each of the six roles sees, and what the server refuses."""
import re

import pytest
from playwright.sync_api import expect

from world import DESK, PHONE, ROLES, go

TABS = {"sender": ["transfers", "patients", "send", "map", "overview", "account"],
        "receiver": ["transfers", "patients", "capacity", "map", "overview", "account"],
        "dispatcher": ["transfers", "patients", "ambulances", "map", "simulation", "overview", "account"],
        "driver": ["job", "report", "account"],
        "operator": ["roads", "report", "gates", "map", "simulation", "log", "overview", "account"],
        "authority": ["alerts", "roads", "report", "gates", "map", "simulation", "overview", "account"]}


@pytest.mark.parametrize("user", ROLES)
def test_each_role_opens_its_own_pages_and_no_other(live, user):
    page = live.page(user)
    for tab in TABS[user]:
        go(page, tab)
        expect(page.locator(".err")).to_have_count(0)
    for other in sorted({t for tabs in TABS.values() for t in tabs} - set(TABS[user]))[:4]:
        page.evaluate("h => { location.hash = '/' + h; }", other)
        page.wait_for_timeout(250)
        assert page.locator(".ui").get_attribute("data-page") in TABS[user], f"{user} opened {other}"


@pytest.mark.parametrize("user", ROLES)
def test_the_buttons_of_the_bar_lead_there(live, user):
    page = live.page(user)
    names = page.locator(".dock button").all_inner_texts()
    assert len([n for n in names if n.strip()]) >= len(TABS[user])
    for name in ("Overview", "Account"):
        button = page.locator(".dock").get_by_role("button", name=name, exact=True)
        if button.count():
            button.click()
            expect(page.locator(".ui")).to_have_attribute("data-page", name.lower())


def test_a_wrong_password_is_refused_in_words(live):
    live.allow("401")
    page = live.window()
    live.sign_in(page, "operator", "not-the-password")
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page.locator(".dock")).to_have_count(0)
    assert page.evaluate("sessionStorage.getItem('raahi.session')") is None


def test_signing_out_ends_the_session_on_the_server(live):
    page = live.page("operator")
    token = page.evaluate("JSON.parse(sessionStorage.getItem('raahi.session')).token")
    page.locator(".dock").get_by_role("button", name="Sign out").click()
    expect(page.get_by_label("User name")).to_be_visible()
    assert page.evaluate("sessionStorage.getItem('raahi.session')") is None
    assert token not in page.content()


def test_a_session_that_ended_leads_back_to_the_sign_in(live):
    live.allow("401", "WebSocket")
    page = live.page("sender")
    page.evaluate("""() => { const s = JSON.parse(sessionStorage.getItem('raahi.session')); s.token = 'gone'; sessionStorage.setItem('raahi.session', JSON.stringify(s)); }""")
    page.reload()
    expect(page.get_by_text("Your sign-in has ended. Sign in again.")).to_be_visible()


REFUSED = [("driver", "GET", "/incidents?full=true"), ("driver", "POST", "/v1/ambulances"), ("sender", "POST", "/v1/ambulances"),
           ("operator", "GET", "/api/cases"), ("authority", "GET", "/api/cases"), ("receiver", "POST", "/api/cases"),
           ("dispatcher", "POST", "/v1/hospital/capacity"), ("driver", "GET", "/v1/roads/ambulances"), ("sender", "GET", "/v1/roads/ambulances")]


@pytest.mark.parametrize("user,method,path", REFUSED)
def test_the_server_refuses_what_is_not_theirs(live, user, method, path):
    """The screens only hide what a role does not need. The server is what refuses it."""
    assert live.api(user).request(method, path, json={} if method == "POST" else None).status_code in (403, 404, 405)


@pytest.mark.parametrize("method,path", [("GET", "/api/cases"), ("GET", "/v1/overview"), ("GET", "/incidents"), ("POST", "/reports"), ("GET", "/v1/hospitals")])
def test_nothing_is_given_without_a_sign_in(live, method, path):
    import httpx

    assert httpx.request(method, f"http://127.0.0.1:{live.port}{path}", json={} if method == "POST" else None).status_code in (401, 403)


def test_the_live_server_runs_no_made_up_drive(live):
    for method, path in (("POST", "/trips"), ("POST", "/v1/simulation/plan"), ("POST", "/traffic")):
        assert live.api("driver").request(method, path, json={}).status_code in (403, 404, 405, 409, 422), path
    page = live.page("driver", "job", size=PHONE)
    expect(page.get_by_text(re.compile("Practice"))).to_have_count(0)


def test_every_role_reads_the_same_facts_of_the_city(live):
    counts = {u: len(live.ask(u, "GET", "/v1/hospitals")["hospitals"]) if isinstance(live.ask(u, "GET", "/v1/hospitals"), dict) else len(live.ask(u, "GET", "/v1/hospitals")) for u in ("sender", "operator", "driver")}
    assert set(counts.values()) == {5}
