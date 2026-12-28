"""Live operation on PostgreSQL: nothing invented, everything kept. Runs on a database of its own (scripts/test_postgres.py makes one; without it one
is made here). Left out if Docker is not running. The people and vehicles below exist in that throw-away database only."""
import json
import os
import sys
import time
from datetime import timedelta
from pathlib import Path

import psycopg
import pytest
import sqlalchemy
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import api_run
import ways_api
from test_postgres import scratch
from v1 import api as v1_api, db, settings as v1_settings
from v1.providers import Answer
from v1.roads import DATA

USERS = {**api_run.ACCOUNTS, "receiver5": "receiving_hospital"}
FORM = {"priority": "urgent", "reason": "Leg fracture after a fall", "needs": ["icu_bed", "oxygen"], "age_group": "adult", "ambulance_type": "basic",
        "receiving_hospital": "H001", "contact_person": "Emergency desk", "staff_confirmed": True}
VAN = {"plate": "HR 26 AB 1234", "type": "advanced", "equipment": ["stretcher", "oxygen", "monitor"], "driver": "driver"}


def reachable():
    try:
        address = v1_settings.settings().database()
        psycopg.connect(address.replace("postgresql+psycopg:", "postgresql:"), connect_timeout=2).close()
        return True
    except (psycopg.OperationalError, AttributeError):
        return False


pytestmark = pytest.mark.skipif(not (DATA / "roads.graphml").exists() or not reachable(), reason="needs the Gurugram map and the database in Docker")


class World:
    def __init__(self):
        self.tokens = {}
        self.start()

    def start(self):
        self.app, self.service = api_run.build(city="gurugram", live=True)
        self.client = TestClient(self.app)

    def __call__(self, user, method, path, want=None, **more):
        if user not in self.tokens:
            self.tokens[user] = self.client.post("/login", json={"username": user, "password": f"pw-of-{user}"}).json()["token"]
        reply = self.client.request(method, path, headers={"Authorization": f"Bearer {self.tokens[user]}"}, **more)
        assert want is None or reply.status_code == want, reply.text
        return reply.json() if want else reply


@pytest.fixture(scope="module")
def live():
    patch, drop = pytest.MonkeyPatch(), lambda: None
    if not os.environ.get("RAAHI_TEST_POSTGRES"):
        import subprocess

        address, drop = scratch()
        patch.setenv("DATABASE_URL", address)
        for step in (["-m", "alembic", "-c", str(ROOT / "alembic.ini"), "upgrade", "head"], [str(ROOT / "src" / "v1" / "hospitals.py"), "import"]):
            subprocess.run([sys.executable, *step], check=True)
    v1_settings.settings.cache_clear(), db.engine.cache_clear()
    patch.setenv("RAAHI_AI", "off")
    patch.setattr(api_run, "demo_passwords", lambda path=None, accounts=None: {name: f"pw-of-{name}" for name in USERS})
    patch.setattr(ways_api, "PER_MINUTE", 100_000)
    yield World()
    db.engine().dispose()
    patch.undo()
    v1_settings.settings.cache_clear(), db.engine.cache_clear()
    drop()


def figure(live, user, name):
    return next((f for f in live(user, "GET", "/v1/overview", 200)["figures"] if f["id"] == name), None)


# ---- the tests build on each other: an empty database first, then a whole transfer ----------------------------------

def test_a_new_database_has_hospitals_and_nothing_else(live):
    assert live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"] == []
    assert live("sender", "GET", "/api/cases", 200)["cases"] == []
    assert figure(live, "operator", "hospitals")["value"] == 5
    assert [figure(live, "operator", k)["value"] for k in ("active", "completed", "ambulances", "connected", "incidents")] == [0] * 5
    assert [figure(live, "sender", k)["value"] for k in ("answers", "no_ambulance", "on_road", "tracked", "closures")] == [0] * 5
    assert figure(live, "driver", "answers")["value"] == 0 and figure(live, "driver", "closures") is None  # a driver has the own transfers only
    average = figure(live, "operator", "average")
    assert average["value"] is None and "needs at least 5" in average["why"]
    options = live("sender", "GET", "/api/options", 200)
    assert options["sample_referrals"] == [] and options["demo_mode"] is False


def test_no_bed_is_claimed_that_no_hospital_told(live):
    found = live("sender", "POST", "/api/hospitals/shortlist", 200, json={"needs": ["icu_bed", "oxygen"]})["hospitals"]
    assert len(found) == 4 and not any(h["matches"] or h["missing"] or h["status"] for h in found)
    assert all(set(h["unknown"]) == {"icu_bed", "oxygen"} and "not told" in h["status_note"] and "SIMULATED" not in h["status_note"] for h in found)


def test_a_hospital_tells_what_it_can_take(live):
    assert live("sender", "POST", "/v1/hospital/capacity", json={"can": {}}).status_code == 403
    assert live("receiver", "POST", "/v1/hospital/capacity", json={"can": {"icu_bed": 501}}).status_code == 422
    assert live("receiver", "GET", "/v1/hospital/capacity", 200)["state"] == "never told"
    assert live("receiver", "POST", "/v1/hospital/capacity", 200, json={"can": {"icu_bed": 2, "ventilator": 0}})["state"] == "current"
    found = {h["id"]: h for h in live("sender", "POST", "/api/hospitals/shortlist", 200, json={"needs": ["icu_bed", "ventilator", "oxygen"]})["hospitals"]}
    assert (found["H001"]["missing"], found["H001"]["unknown"], found["H001"]["matches"]) == (["ventilator"], ["oxygen"], False)
    clock = live.service.clock
    live.service.clock = lambda: clock() + timedelta(hours=7)
    try:
        assert live("receiver", "GET", "/v1/hospital/capacity", 200)["state"] == "too old"
        found = {h["id"]: h for h in live("sender", "POST", "/api/hospitals/shortlist", 200, json={"needs": ["icu_bed"]})["hospitals"]}
        assert found["H001"]["unknown"] == ["icu_bed"] and "too old" in found["H001"]["status_note"]
    finally:
        live.service.clock = clock


@pytest.mark.parametrize("method, path, body", [("GET", "/v1/simulation/road?lat=28.45&lon=77.05", None), ("POST", "/v1/simulation/plan", {"origin": "H001", "destination": "H002"}),
                                                ("POST", "/trips", {"origin": {"lat": 28.45, "lon": 77.05}, "destination": {"lat": 28.46, "lon": 77.06}}),
                                                ("POST", "/trips/x/demo-traffic", {"level": "slow"}), ("POST", "/api/demo/cases/x/drive", {"action": "start"})])
@pytest.mark.parametrize("user", ["operator", "driver", "dispatcher"])
def test_nothing_simulated_can_be_started(live, user, method, path, body):
    assert live(user, method, path, json=body).status_code == 403


def test_the_way_to_the_separate_simulator(live):
    for user in ("operator", "authority", "dispatcher"):
        said = live(user, "GET", "/v1/simulator")
        assert said.status_code == 200 and set(said.json()) == {"running", "port", "command"} and isinstance(said.json()["running"], bool)
    for user in ("driver", "sender"):
        assert live(user, "GET", "/v1/simulator").status_code == 403
    assert live.client.get("/v1/simulator").status_code == 401 and live.client.get("/v1/simulator/hello").status_code in (401, 404)


def test_an_ambulance_is_registered_by_its_service_only(live):
    for user in ("driver", "sender", "operator", "authority"):
        assert live(user, "POST", "/v1/ambulances", json=VAN).status_code == 403
    for wrong in ({"plate": "AMB-01"}, {"driver": "sender"}, {"driver": "nobody"}, {"call_name": "call 9812345678"}, {"extra": 1}):
        assert live("dispatcher", "POST", "/v1/ambulances", json={**VAN, **wrong}).status_code == 422
    made = live("dispatcher", "POST", "/v1/ambulances", 201, json=VAN)
    assert (made["id"], made["lat"], made["tracking"]["state"], made["free"]) == ("HR26AB1234", None, "never", True)
    assert live("dispatcher", "POST", "/v1/ambulances", json=VAN).status_code == 409
    assert live("dispatcher", "POST", "/v1/ambulances", json={**VAN, "plate": "HR26AB1235"}).status_code == 409  # one driver, one ambulance
    changed = live("dispatcher", "POST", "/v1/ambulances/HR26AB1234", 200, json={**VAN, "equipment": ["stretcher", "oxygen", "monitor", "ventilator"]})
    assert "ventilator" in changed["equipment"]
    second = live("dispatcher", "POST", "/v1/ambulances", 201, json={**VAN, "plate": "HR26AB1235", "driver": "driver2", "type": "basic"})
    assert live("dispatcher", "POST", f"/v1/ambulances/{second['id']}/retire", 200, json={"reason": "sold"})["retired"]
    assert [a["id"] for a in live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"]] == ["HR26AB1234"]


def test_a_whole_transfer_with_a_phone_that_reports_where_it_is(live):
    case = live("sender", "POST", "/api/cases", 201, json=FORM)
    assert case["simulated"] is False and case["position"] is None
    free = live("dispatcher", "GET", f"/api/cases/{case['id']}/ambulances", 200)["ambulances"]
    assert free[0]["estimate"] is None and any("not known" in w for w in free[0]["warnings"])  # nobody knows where it is: no minutes
    assert live("driver", "POST", "/v1/driver/location", json={"sharing": True, "lat": 19.07, "lon": 72.87}).status_code == 422
    mine = live("driver", "POST", "/v1/driver/location", 200, json={"sharing": True, "lat": 28.4590, "lon": 77.0720, "accuracy_m": 12.5})
    assert mine["tracking"]["state"] == "live" and mine["last"]["speed_kmh"] is None
    free = live("dispatcher", "GET", f"/api/cases/{case['id']}/ambulances", 200)["ambulances"]
    assert free[0]["estimate"]["minutes"] > 0 and free[0]["tracking"]["accuracy_m"] == 12.5
    assert live("receiver", "POST", f"/api/cases/{case['id']}/answer", 200, json={"answer": "accepted"})
    given = live("dispatcher", "POST", f"/api/cases/{case['id']}/assign", 200, json={"ambulance_id": "HR26AB1234"})
    assert any("not connected" in w for w in given["warnings"])
    assert live("dispatcher", "POST", "/v1/ambulances/HR26AB1234/retire", json={"reason": "sold"}).status_code == 409
    for step in ("accepted", "started"):
        live("driver", "POST", f"/api/cases/{case['id']}/steps", 200, json={"step": step})
    assert live("sender", "GET", f"/api/cases/{case['id']}", 200)["position"] is None  # nothing until the phone sends it, whatever the step
    sent = {"lat": 28.4580, "lon": 77.0715, "seq": 1, "accuracy_m": 8, "speed_kmh": 21.5, "heading": 180}
    live("driver", "POST", f"/api/cases/{case['id']}/position", 200, json=sent)
    seen = live("sender", "GET", f"/api/cases/{case['id']}", 200)["position"]
    assert (seen["lat"], seen["accuracy_m"], seen["speed_kmh"], seen["heading"], seen["simulated"]) == (28.4580, 8, 21.5, 180, False) and seen["received_at"]
    assert live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"][0]["lat"] == 28.4580
    for step in ("reached_patient", "patient_on_board", "on_the_way", "reached_hospital", "handover_done"):
        live("driver", "POST", f"/api/cases/{case['id']}/steps", 200, json={"step": step})
    assert live("receiver", "POST", f"/api/cases/{case['id']}/received", 200)["status"] == "closed"
    van = live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"][0]
    assert van["free"] and van["lat"] == 28.4580  # not put at the hospital: only the phone says where it is
    assert figure(live, "operator", "completed")["value"] == 1 and figure(live, "operator", "average")["value"] is None
    assert figure(live, "receiver2", "completed")["value"] == 0  # another hospital: not its transfer
    live.case = case


def test_it_is_all_there_after_a_restart(live):
    live.tokens.clear()
    live.start()
    assert live("sender", "GET", f"/api/cases/{live.case['id']}", 200)["status"] == "closed"
    assert [a["id"] for a in live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"]] == ["HR26AB1234"]
    assert live("receiver", "GET", "/v1/hospital/capacity", 200)["told"]["can"] == {"icu_bed": 2, "ventilator": 0}
    assert len(live("sender", "GET", f"/api/cases/{live.case['id']}/timeline", 200)["steps"]) >= 10


def test_sharing_can_be_switched_off_and_the_place_gets_old(live):
    assert live("driver", "POST", "/v1/driver/location", 200, json={"sharing": False})["tracking"]["state"] == "off"
    van = live("dispatcher", "GET", "/api/ambulances", 200)["ambulances"][0]
    assert van["tracking"]["state"] == "off" and van["lat"] is not None  # the last known place, said to be that
    assert live("driver", "POST", "/v1/driver/location", 200, json={"sharing": True, "lat": 28.46, "lon": 77.07, "age_s": 7200})["last"]["lat"] == van["lat"]  # older than the last one: not used
    live("driver", "POST", "/v1/driver/location", 200, json={"sharing": True, "lat": 28.46, "lon": 77.07})
    clock = live.service.clock
    try:
        live.service.clock = lambda: clock() + timedelta(seconds=60)
        assert live("driver", "GET", "/v1/driver/location", 200)["tracking"]["state"] == "stale"
        live.service.clock = lambda: clock() + timedelta(hours=13)
        time.sleep(2.5)  # the clock of the workflow runs every second
        with psycopg.connect(v1_settings.settings().database().replace("postgresql+psycopg:", "postgresql:")) as s:  # every sign-in has ended by then too
            assert s.execute("SELECT data FROM ops.wf_duty WHERE driver='driver'").fetchone()[0] is None  # forgotten after half a day
    finally:
        live.service.clock = clock
    for user in ("sender", "receiver", "operator", "authority", "dispatcher"):
        assert live(user, "GET", "/v1/driver/location").status_code == 403
    for user in ("sender", "receiver", "operator", "authority", "driver"):
        assert live(user, "GET", "/v1/drivers").status_code == 403


def test_the_service_sees_a_driver_connect_and_leave(live):
    def next_presence(socket):
        while True:
            said = socket.receive_json()
            if said["type"] == "presence":
                return said["drivers"]["HR26AB1234"]
    token = lambda user: (live(user, "GET", "/api/me"), live.tokens[user])[1]
    with live.client.websocket_connect("/api/live") as service:
        service.send_json({"token": token("dispatcher")})
        assert next_presence(service).startswith("disconnected")
        with live.client.websocket_connect("/api/live") as phone:
            phone.send_json({"token": token("driver")})
            assert next_presence(service).startswith("connected")
        assert next_presence(service).startswith("disconnected")


def test_a_boundary_is_judged_by_an_operator_and_only_asks_the_driver(live):
    features = live("operator", "GET", "/v1/hospitals/features?hospital_id=H001", 200)["features"]
    site = next(f for f in features if f["properties"]["kind"] in ("hospital_site", "possible_enclosure"))
    other = next(f for f in features if f["geometry"]["type"] == "Point")
    good = {"status": "verified", "from_feature": site["id"], "source": "walked along it", "verified_on": "2026-12-28"}
    assert live("sender", "POST", "/v1/hospitals/H001/boundary", json=good).status_code == 403
    assert live("operator", "POST", "/v1/hospitals/H002/boundary", json=good).status_code == 422
    assert live("operator", "POST", "/v1/hospitals/H001/boundary", json={**good, "from_feature": other["id"]}).status_code == 422
    assert live("operator", "POST", "/v1/hospitals/H001/boundary", 200, json=good)["ambulance_routing"] == "disabled"
    assert live("operator", "POST", "/v1/hospitals/H001/boundary", json=good).status_code == 409
    from shapely.geometry import shape

    inside = shape(site["geometry"]).representative_point()
    case = live("sender", "POST", "/api/cases", 201, json=FORM)["id"]
    live("receiver", "POST", f"/api/cases/{case}/answer", 200, json={"answer": "accepted"})
    live("dispatcher", "POST", f"/api/cases/{case}/assign", 200, json={"ambulance_id": "HR26AB1234"})
    for step in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way"):
        live("driver", "POST", f"/api/cases/{case}/steps", 200, json={"step": step})
    said = live("driver", "POST", f"/api/cases/{case}/position", 200, json={"lat": 28.4509, "lon": 77.0875, "seq": 1})
    assert "inside_hospital" not in said or said["inside_hospital"] is None
    said = live("driver", "POST", f"/api/cases/{case}/position", 200, json={"lat": inside.y, "lon": inside.x, "seq": 2, "age_s": 0})
    said = live("driver", "POST", f"/api/cases/{case}/position", 200, json={"lat": inside.y, "lon": inside.x, "seq": 3, "age_s": 0})
    assert said["inside_hospital"] == "H001" and live("driver", "GET", f"/api/cases/{case}", 200)["driver_step"] == "on_the_way"  # never by itself
    live("sender", "POST", f"/api/cases/{case}/cancel", 200, json={"reason": "test of the edge"})


def test_public_warnings_are_refused_because_nobody_would_be_warned(live):
    case = live("sender", "POST", "/api/cases", 201, json={**FORM, "priority": "critical"})["id"]
    live("receiver", "POST", f"/api/cases/{case}/answer", 200, json={"answer": "accepted"})
    live("dispatcher", "POST", f"/api/cases/{case}/assign", 200, json={"ambulance_id": "HR26AB1234"})
    for step in ("accepted", "started", "reached_patient", "patient_on_board"):
        live("driver", "POST", f"/api/cases/{case}/steps", 200, json={"step": step})
    alert = live("authority", "GET", "/api/alerts", 200)["alerts"][0]
    assert alert["simulated"] is False
    assert live("authority", "POST", f"/api/alerts/{alert['id']}/action", json={"action": "approve_public"}).status_code == 403
    assert live("authority", "POST", f"/api/alerts/{alert['id']}/action", 200, json={"action": "acknowledge"})["state"] == "acknowledged"
    live("sender", "POST", f"/api/cases/{case}/cancel", 200, json={"reason": "test of the alert"})


def test_no_word_of_simulation_or_demo_reaches_a_person(live):
    for user, path in (("sender", "/api/cases"), ("dispatcher", "/api/ambulances"), ("dispatcher", "/api/events"), ("authority", "/api/alerts?open_only=false"), ("operator", "/v1/overview"), ("driver", "/api/events")):
        said = live(user, "GET", path)
        assert said.status_code == 200 and "SIMULATED" not in said.text and "fictional" not in said.text.lower() and '"simulated":true' not in said.text.replace(" ", "")


def test_the_pages_of_the_demo_are_not_served(live):
    for path in ("/classic/", "/drive/", "/ops/", "/gurugram/"):
        assert live.client.get(path).status_code == 404


def test_no_server_key_reaches_a_screen(live):
    config = v1_settings.settings()
    hidden = [s.get_secret_value() for s in (config.google_key, config.mappls_key, config.tomtom_key, config.postgres_password, config.redis_password) if s]
    for path in ("/v1/map/config", "/v1/providers", "/v1/status", "/api/options", "/"):
        text = live("sender", "GET", path).text
        assert not any(key in text for key in hidden), path
    assert live("sender", "GET", "/v1/map/config", 200)["mode"] == "live"


def test_a_provider_is_checked_rarely_and_its_change_is_kept(live, monkeypatch):
    from v1 import sources

    asked = []
    monkeypatch.setitem(sources.CHECKS, "mappls", lambda hub: (asked.append(1), hub.health.told(Answer("mappls", "refused", why="made up for this test"))))
    assert live("sender", "POST", "/v1/providers/mappls/check").status_code == 403
    live("operator", "GET", "/v1/providers", 200)
    assert live("operator", "POST", "/v1/providers/mappls/check").status_code == 409 and asked == []  # zero-cost mode
    monkeypatch.setattr(v1_api.Hub, "off", lambda self, name: "")  # as if the owner had approved it
    if v1_settings.settings().mappls_key:
        assert live("operator", "POST", "/v1/providers/mappls/check", 200)["state"] == "refused"
        assert live("operator", "POST", "/v1/providers/mappls/check").status_code == 429 and len(asked) == 1
        with db.session() as s:
            assert s.execute(sqlalchemy.text("SELECT state FROM provider_health WHERE provider='mappls' ORDER BY id DESC LIMIT 1")).scalar() == "refused"
    assert live("operator", "POST", "/v1/providers/tomtom/check").status_code == 404
    sources_said = {s["id"]: s["state"] for s in live("sender", "GET", "/v1/providers", 200)["incident_sources"]}
    assert sources_said["mappls"] == "not in this account" and sources_said["official"] == "no feed" and sources_said["tomtom"] == "not permitted"


def test_the_records_hold_no_secret_place_of_an_ended_transfer(live):
    with psycopg.connect(v1_settings.settings().database().replace("postgresql+psycopg:", "postgresql:")) as s:
        assert s.execute("SELECT count(*) FROM ops.wf_track").fetchone()[0] == 0
        assert "pw-of-" not in json.dumps(s.execute("SELECT * FROM ops.users").fetchall(), default=str)


def test_every_map_is_told_who_decided_about_a_road(live):
    """Not looked at, decided by our operator, and confirmed by the authority are three different things."""
    home = live("operator", "GET", "/v1/hospitals", 200)["hospitals"][0]["campus"]
    sent = live("driver", "POST", "/reports", json={"lat": home["lat"], "lon": home["lon"], "type": "accident", "passability": "closed", "direction": "unknown", "stopped_or_passenger": True}).json()
    mine = lambda: next(r for r in live("sender", "GET", "/v1/roads/status", 200)["reports"] if r["id"] == sent["incident_id"])
    assert (mine()["status"], mine()["decided_by"]) == ("unverified", None)
    for who in ("operator", "authority"):
        now = next(i for i in live(who, "GET", "/incidents?full=true", 200)["incidents"] if i["id"] == sent["incident_id"])
        road = now["choices"][0]
        live(who, "POST", f"/incidents/{now['id']}/status", 200, json={"action": "close", "reason": "seen on the spot", "expected_version": now["version"], "road": road["road"], "direction": road["directions"][0]["key"]})
        assert mine()["decided_by"] == who
    assert live("sender", "POST", f"/incidents/{sent['incident_id']}/status", json={"action": "open", "reason": "x", "expected_version": 1}).status_code == 403


def test_a_lost_connection_is_opened_again_but_a_closed_store_stays_closed(live):
    import sqlite3

    import pg_ops

    store = pg_ops.Pg(live.service.store.db.address)
    store.db.close()  # as if the database had gone away
    assert store.execute("SELECT 1").fetchall()[0][0] == 1
    store.close()
    with pytest.raises(sqlite3.ProgrammingError):
        store.execute("SELECT 1")
    assert store.db.closed


# ---- what the driver and the people who watch the roads are told ---------------------------------------------------

def test_the_driver_is_told_about_gates_and_a_wrong_way_and_the_operator_sees_the_ambulance(live):
    engine, env = live.service.env.engine, live.service.env
    net = engine.router.net
    case = live("sender", "POST", "/api/cases", 201, json=FORM)["id"]
    live("receiver", "POST", f"/api/cases/{case}/answer", 200, json={"answer": "accepted"})
    live("dispatcher", "POST", f"/api/cases/{case}/assign", 200, json={"ambulance_id": "HR26AB1234"})
    for step in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way"):
        live("driver", "POST", f"/api/cases/{case}/steps", 200, json={"step": step})
    assert live("driver", "GET", f"/v1/cases/{case}/route", 200)["wrong_way"] is False

    # a long one-way road with no other road beside it
    alone = lambda i: all(abs((net.edges[j].bearing(o) - net.edges[i].bearing(200) + 180) % 360 - 180) < 45
                          for j, o, _, _ in net.candidates(*net.edges[i].line.interpolate(200).coords[0], 40))
    road = next(i for i, e in enumerate(net.edges) if e.length > 450 and i not in engine.router.unusable and alone(i)
                and not any(net.reverse_of(i, j) for j in net.out.get(e.v, ())))

    def drive(backwards, seq):
        for n in range(14):
            point = net.edges[road].line.interpolate(340 - n * 10 if backwards else 60 + n * 10)
            lat, lon = env.latlon(point.x, point.y)
            live("driver", "POST", f"/api/cases/{case}/position", 200, json={"lat": float(lat), "lon": float(lon), "seq": seq + n, "age_s": 0})
        return live("driver", "GET", f"/v1/cases/{case}/route", 200)

    assert drive(False, 100)["wrong_way"] is False
    assert drive(True, 200)["wrong_way"] is True

    way = live("driver", "GET", f"/v1/cases/{case}/route", 200)
    assert all({"id", "label", "road", "lat", "lon", "mark"} <= set(g) and g["mark"] != "open" for g in way["gates"])
    seen = live("operator", "GET", "/v1/roads/ambulances", 200)["ambulances"]
    assert [a["ambulance"] for a in seen] == ["HR26AB1234"] and seen[0]["coords"] and seen[0]["position"]["stale"] is False
    text, mine = json.dumps(seen), live("sender", "GET", f"/api/cases/{case}", 200)
    assert mine["patient_code"] not in text and FORM["reason"] not in text and case not in text and "urgent" not in text
    assert live("authority", "GET", "/v1/roads/ambulances").status_code == 200
    assert {live(u, "GET", "/v1/roads/ambulances").status_code for u in ("sender", "receiver", "driver", "dispatcher")} == {403}
    live("sender", "POST", f"/api/cases/{case}/cancel", 200, json={"reason": "test of the warnings"})
    assert live("operator", "GET", "/v1/roads/ambulances", 200)["ambulances"] == []


def test_a_gate_an_operator_marks_open_is_not_warned_about(live):
    engine = live.service.env.engine
    edge, gate = next((i, g.gate_id) for i, on in engine.gates_on.items() for g in on if g.road and not engine.marks.get(g.gate_id))
    from types import SimpleNamespace

    from ways import Ways

    ways = Ways(SimpleNamespace(service=live.service))
    assert gate in [g["id"] for g in ways.gates({"segments": [edge]})]
    shown = next(g for g in live("operator", "GET", "/gates?q=" + engine.gates[gate].road, 200)["gates"] if g["id"] == gate)
    done = live("operator", "POST", f"/gates/{gate}/status", 200, json={"state": "open", "reason": "seen on the spot", "expected_version": shown["version"]})
    assert done["mark"] == "open" and gate not in [g["id"] for g in ways.gates({"segments": [edge]})]
    assert live("driver", "POST", f"/gates/{gate}/status", json={"state": "locked", "reason": "x", "expected_version": done["version"]}).status_code == 403
