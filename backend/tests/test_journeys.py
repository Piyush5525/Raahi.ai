"""Test journeys, the state of the parts and the counts of the overview, on a throw-away database of their own. Every drive below is made up for the test."""
import pytest
from test_live import live, pytestmark  # noqa: F401  the same world, a new database

from v1 import plan
from v1.models import Journey
from v1.roads import CFG

START = {"consent": True, "no_patient": True, "destination": "H002", "lat": 28.43853, "lon": 77.04025, "age_s": 3}
END = {"finished": True, "reached": True, "elapsed_s": 600, "fixes": 120, "accuracy_mean_m": 7.5, "accuracy_worst_m": 20, "gaps": 0, "deviation_max_m": 30}
RULE = CFG["journeys"]


def later(live, monkeypatch, seconds):
    clock = live.service.clock
    from datetime import timedelta
    monkeypatch.setattr(live.service, "clock", lambda: clock() + timedelta(seconds=seconds))


def test_congestion_detail_always_adds_up_to_a_hundred():
    for n in range(0, 1001):
        c = plan.coverage({"unknown_share": n / 1000})
        assert c["known_pct"] + c["unknown_pct"] == 100 and 0 <= c["known_pct"] <= 100
    assert plan.coverage({"unknown_share": 0.855})["unknown_pct"] in (85, 86)
    assert plan.coverage({"unknown_share": None}) is None and plan.coverage({"unknown_share": 0.2, "coverage_measured": False}) is None


@pytest.mark.parametrize("change, code", [({"consent": False}, 422), ({"no_patient": False}, 422), ({"age_s": RULE["fix_age_s"] + 60}, 422), ({"destination": "H099"}, 404), ({"destination": "H001"}, 422), ({"lat": 28.6, "lon": 77.2}, 422), ({"name": "a person"}, 422)])
def test_a_journey_does_not_start_without_consent_or_a_fresh_place(live, change, code):
    assert live("driver", "POST", "/v1/journeys", json={**START, **change}).status_code == code
    assert live("driver", "GET", "/v1/journeys", 200)["mine"] == []


def test_only_the_crew_and_only_ones_own_journey(live):
    for user in ("sender", "receiver", "authority"):
        assert live(user, "GET", "/v1/journeys").status_code == 403 and live(user, "POST", "/v1/journeys", json=START).status_code == 403
    name = live("driver", "POST", "/v1/journeys", 201, json=START)["journey"]["id"]
    assert live("driver", "POST", "/v1/journeys", json=START).status_code == 409  # one at a time
    for what, body in (("end", END), ("remove", None)):
        assert live("operator", "POST", f"/v1/journeys/{name}/{what}", json=body).status_code == 404
    assert live("operator", "GET", "/v1/journeys", 200)["mine"] == []
    assert live("driver", "POST", f"/v1/journeys/{name}/remove", 200)["removed"] and live("driver", "GET", "/v1/journeys", 200)["mine"] == []


def test_nothing_about_places_or_paid_times_is_kept(live, monkeypatch):
    class Google:
        def plan(self, a, b):
            from v1.providers import Answer
            return Answer("google", "ok", [{"seconds": 777}])
    from v1.api import Hub
    monkeypatch.setattr(Hub, "google", Google(), raising=False)
    got = live("driver", "POST", "/v1/journeys", 201, json={**START, "also": "google"})
    assert got["other"]["seconds"] == 777 and got["other"]["stored"] is False and set(got["journey"]["etas"]) == {"own"}
    assert not {"lat", "lon", "path", "destination", "hospital_id"} & set(Journey.__table__.columns.keys())
    live("driver", "POST", f"/v1/journeys/{got['journey']['id']}/remove", 200)


def test_in_zero_cost_mode_no_provider_is_compared(live):
    got = live("driver", "POST", "/v1/journeys", 201, json={**START, "also": "mapbox"})
    assert got["other"]["seconds"] is None and "zero-cost" in got["other"]["why"]
    live("driver", "POST", f"/v1/journeys/{got['journey']['id']}/remove", 200)


def test_an_average_needs_enough_valid_journeys(live, monkeypatch):
    def drive(**more):
        got = live("driver", "POST", "/v1/journeys", 201, json=START)["journey"]
        with monkeypatch.context() as m:
            later(live, m, 3600)
            return got["etas"]["own"], live("driver", "POST", f"/v1/journeys/{got['id']}/end", 200, json={**END, **more})
    name = live("driver", "POST", "/v1/journeys", 201, json=START)["journey"]["id"]
    assert live("driver", "POST", f"/v1/journeys/{name}/end", json=END).status_code == 422  # ten minutes cannot have passed yet
    live("driver", "POST", f"/v1/journeys/{name}/remove", 200)
    for wrong, why in (({"reached": False}, "destination"), ({"gap_total_s": 500, "gaps": 2, "gap_longest_s": 400}, "GPS"), ({"finished": False}, "not finished"), ({"elapsed_s": 5}, "short")):
        _, row = drive(**wrong)
        assert not row["valid"] and why in row["why_not"]
    for n in range(RULE["min_valid"]):
        said = live("driver", "GET", "/v1/journeys", 200)["providers"][0]
        assert said["valid"] == n and said["mean_abs_s"] is None and not said["enough"]
        eta, row = drive(elapsed_s=600 + 10 * n)
        assert row["valid"] and row["abs_error_s"] == abs(600 + 10 * n - eta)
    done = live("driver", "GET", "/v1/journeys", 200)
    own = done["providers"][0]
    off = [abs(600 + 10 * n - eta) for n in range(RULE["min_valid"])]
    assert own["enough"] and own["mean_abs_s"] == round(sum(off) / len(off)) and done["closest"] is None  # one provider is no comparison


def test_the_state_of_the_parts_is_told_without_asking_outside(live):
    for user in ("sender", "receiver", "dispatcher", "driver", "operator", "authority"):
        parts = {p["id"]: p for p in live(user, "GET", "/v1/system", 200)["parts"]}
        assert {"database", "websocket", "traffic_google", "traffic_mapbox", "traffic_mappls", "incidents", "freshness"} <= set(parts)
        assert ("gps" in parts) == (user in ("dispatcher", "operator", "authority"))
        assert parts["database"]["state"] == "good" and parts["traffic_mapbox"]["state"] == "unknown" and "Live traffic unavailable" in parts["traffic_mapbox"]["text"]


def test_a_closed_road_is_counted_and_an_unknown_is_never_a_zero(live):
    figures = lambda: {f["id"]: f for f in live("operator", "GET", "/v1/overview", 200)["figures"]}
    before = figures()
    assert before["closures"]["value"] == 0 and {f["group"] for f in before.values()} <= {"fleet", "transfers", "hospitals", "traffic", "incidents", "gps"}
    assert all(f["value"] is not None or f["why"] for f in before.values())
    lat, lon = live("operator", "GET", "/v1/routes/compare?origin=H001&destination=H002", 200)["routes"][0]["coords"][20]
    n = live("driver", "POST", "/reports", json={"lat": lat, "lon": lon, "type": "accident", "passability": "unsure", "direction": "unknown", "stopped_or_passenger": True}).json()["incident_id"]
    assert figures()["closures"]["value"] == 0 and figures()["to_check"]["value"] == 1  # a report alone closes nothing
    i = next(x for x in live("operator", "GET", "/incidents?full=true", 200)["incidents"] if x["id"] == n)
    road = i["choices"][0]
    live("operator", "POST", f"/incidents/{n}/status", 200, json={"action": "close", "reason": "seen", "expected_version": i["version"], "road": road["road"], "direction": road["directions"][0]["key"]})
    assert figures()["closures"]["value"] == 1 and figures()["to_check"]["value"] == 0
    told = {f["id"]: f["value"] for f in live("sender", "GET", "/v1/overview", 200)["figures"]}
    assert told["closures"] == 1 and "to_check" not in told  # a hospital sees the decision, not the reports behind it
