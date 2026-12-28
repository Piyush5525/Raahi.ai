"""Zero-cost mode: with every key set, nothing that could send a bill is asked, and no page may ask it either."""
import re

import httpx
import pytest
from test_v1 import client, hub

import no_outside
from api_app import page_rules
from v1 import settings as S
from v1 import sources
from v1.roads import CFG
from v1.providers.web import Limit, Web

KEYS = {"Google_Routes_API": "routes-key", "VITE_GOOGLE_MAPS_API_KEY": "browser-key", "MAPBOX_API": "pk.public", "Mappls_MapmyIndia": "mappls-key", "cesium_ion": "ion-token", "TOMTOM_API_KEY": "tomtom-key", "HERE_API_KEY": "here-key"}
ON = {"RAAHI_ZERO_COST": False, "RAAHI_APPROVED_PROVIDERS": "google_maps, google,Mapbox,mappls,cesium,tomtom"}
A, B = (28.4385, 77.0402), (28.4572, 77.0728)


@pytest.fixture
def asked(monkeypatch):
    """Every request that would have left this computer."""
    out = []

    def answer(request):
        out.append(request.url.host)
        return httpx.Response(200, json={})
    real = httpx.Client.__init__
    monkeypatch.setattr(httpx.Client, "__init__", lambda self, **more: real(self, **{**more, "transport": httpx.MockTransport(answer)}))
    return out


def ask_all(h):
    return [h.google.routes([A, B]), h.google.plan(A, B), h.mapbox.plan(A, B), h.mappls.compare(A, B), h.traffic.flow(*A), h.incidents.incidents(CFG["bbox"])]


def test_it_is_on_when_nothing_is_said_and_every_key_is_there(asked):
    h = hub(**KEYS)
    assert h.config.zero_cost and not any(h.config.permits(p) for p in S.OUTSIDE)
    for answer in ask_all(h):
        found = answer if isinstance(answer, dict) else vars(answer)
        assert "zero-cost" in repr(found)
    assert asked == []


@pytest.mark.parametrize("more", [{"RAAHI_ZERO_COST": False}, {"RAAHI_APPROVED_PROVIDERS": "mapbox,google,cesium"}, {"RAAHI_ZERO_COST": False, "RAAHI_APPROVED_PROVIDERS": "all"}, {"RAAHI_ZERO_COST": False, "RAAHI_APPROVED_PROVIDERS": "*"}])
def test_one_of_the_two_switches_is_not_enough(asked, more):
    h = hub(**KEYS, **more)
    ask_all(h)
    assert asked == [] and h.browser_may() == frozenset()


def test_a_wrong_word_stops_the_start_instead_of_switching_it_off():
    with pytest.raises(ValueError):
        hub(RAAHI_ZERO_COST="maybe")


def test_only_the_approved_provider_is_asked(asked):
    h = hub(**KEYS, RAAHI_ZERO_COST=False, RAAHI_APPROVED_PROVIDERS="mapbox")
    ask_all(h)
    assert set(asked) == {"api.mapbox.com"} and h.browser_may() == {"mapbox"}


def test_the_integrations_are_still_there_when_approved(asked):
    ask_all(hub(**KEYS, **ON))
    assert {"routes.googleapis.com", "api.mapbox.com", "route.mappls.com", "api.tomtom.com"} <= set(asked)


def test_what_was_kept_from_a_provider_is_not_shown_either():
    class Kept:
        def get(self, key): return {"data": {"old": 1}, "asked_at": "2026-01-01T00:00:00+00:00"}
    got = Web("mapbox", "key", Limit("mapbox", 9, 9), Kept(), off="off").ask("GET", "https://example.org", keep_as="x")
    assert got.state == "switched_off" and got.data is None


def test_no_key_reaches_a_browser():
    h = hub(**KEYS)
    got = client(h).get("/v1/map/config")
    assert not any(k in got.text for k in KEYS.values())
    assert set(got.json()["off"]) == {"google", "mapbox", "cesium", "mappls"}
    on = client(hub(**KEYS, **ON)).get("/v1/map/config").json()
    assert (on["mapbox_token"], on["google_maps_key"], on["cesium_token"], on["off"]) == ("pk.public", "browser-key", "ion-token", {})
    assert client(hub(**{**KEYS, "MAPBOX_API": "sk.secret"}, **ON)).get("/v1/map/config").json()["mapbox_token"] is None


def test_the_check_button_asks_nothing(asked, monkeypatch):
    h = hub(**KEYS)
    monkeypatch.setattr(sources.Health, "of", lambda self, name: None)
    c = client(h)
    assert c.post("/v1/providers/mapbox/check").status_code == 409
    said = {p["id"]: p for p in c.get("/v1/providers").json()["providers"]}
    assert all(said[p]["state"] == "switched off" and not said[p]["can_check"] for p in ("google_maps", "google", "mapbox", "mappls", "cesium"))
    assert said["tomtom"]["state"] == "not permitted" and said["own"]["state"] == "working" and asked == []


def test_the_page_rules_name_no_outside_address():
    assert "http" not in page_rules(frozenset())
    assert "mapbox.com" in page_rules({"mapbox"}) and "google" not in page_rules({"mapbox"})
    assert re.findall(r"https://[^ ;]*cesium[^ ;]*", page_rules({"cesium"})) and "'unsafe-eval'" not in page_rules({"mapbox", "google_maps", "cesium"})


def test_the_built_screens_hold_no_key():
    from api_run import NEW_WEB
    if not (NEW_WEB / "index.html").exists():
        pytest.skip("the screens are not built")
    tokens = [f.name for f in NEW_WEB.rglob("*.js") if re.search(r"pk\.eyJ[\w-]{20,}|AIza[\w-]{30,}", f.read_text(encoding="utf-8", errors="ignore"))]
    assert not tokens


def test_the_tests_cannot_leave_this_computer():
    with pytest.raises(no_outside.Outside):
        no_outside.getaddrinfo("example.org", 443)
    assert no_outside.ours("127.0.0.1") and no_outside.ours("localhost") and not no_outside.ours("8.8.8.8")


def test_a_paid_map_opens_only_when_chosen_and_only_so_often(asked):
    assert client(hub(**KEYS)).post("/v1/map/open/mapbox", json={}).status_code == 409
    h = hub(**KEYS, **ON)
    h.openings["google"] = ("google_maps", Limit("test", 99, 2))
    c = client(h)
    assert [c.post("/v1/map/open/google", json={}).status_code for _ in range(3)] == [200, 200, 429]
    assert c.post("/v1/map/open/mapbox", json={}).status_code == 200 and c.post("/v1/map/open/other", json={}).status_code == 422
    assert asked == []


def test_the_limits_stay_under_what_is_free_each_month():
    free = {"google": 5_000, "google_maps": 10_000, "mapbox": 100_000, "mapbox_map": 50_000}  # read on 28 December 2026 (API_COST_REPORT.md)
    assert all(CFG["limits"][name]["per_day"] * 31 < most for name, most in free.items())
