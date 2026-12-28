"""V1, Gurugram: providers without any outside request, the hospital files, and rules about access and privacy.
The parts that need the database are at the end; they run in a transaction that is thrown away and are left out if Docker is not running."""
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api_service import Refused
from v1 import api, db, hospitals as H, preview
from v1.providers import EMPTY_NOTE, Answer, Route, with_delays
from v1.providers.google import GoogleRoutes
from v1.providers.osrm import Osrm
from v1.providers.tomtom import Feed, TomTomFlow, TomTomIncidents
from v1.providers.web import Limit, Web, may_keep_s
from v1.settings import Settings, make_missing
from v1.tracking import Tracker

ROOT = Path(__file__).resolve().parents[1]
KEY = "made-up-key-123"
SRC = ROOT / "src"


class Memory:
    def __init__(self):
        self.kept, self.counts = {}, {}

    def get(self, key):
        return self.kept.get(key)

    def put(self, key, value, seconds):
        self.kept[key] = json.loads(json.dumps(value))

    def count(self, key, seconds):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]


def web(reply, key=KEY, cache=None, limit=None):
    asked = []

    def answer(request):
        asked.append(request)
        out = reply(request) if callable(reply) else reply
        if isinstance(out, Exception):
            raise out
        return out
    w = Web("test", key, limit or Limit("test", 100, 1000), cache, httpx.MockTransport(answer))
    return w, asked


FLOW = {"flowSegmentData": {"frc": "FRC2", "currentSpeed": 20, "freeFlowSpeed": 40, "currentTravelTime": 90, "freeFlowTravelTime": 45, "confidence": 0.9, "roadClosure": False,
                            "coordinates": {"coordinate": [{"latitude": 28.45, "longitude": 77.03}, {"latitude": 28.46, "longitude": 77.04}]}}}


def incident(kind=1, **more):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [77.0, 28.4]}, "properties": {"id": "x", "iconCategory": kind, "delay": 60, "events": [{"description": "Accident"}], **more}}


# ---- providers ---------------------------------------------------------------

def test_flow_is_read():
    w, asked = web(httpx.Response(200, json=FLOW))
    a = TomTomFlow(w).flow(28.45, 77.03)
    assert a.ok and (a.data["current_kmh"], a.data["free_flow_kmh"], a.data["congestion"], a.data["delay_s"], a.data["road_closed"]) == (20, 40, 0.5, 45, False)
    assert a.data["geometry"][0] == [77.03, 28.45] and len(asked) == 1


def test_incidents_are_read_and_an_empty_list_is_not_all_clear():
    a = TomTomIncidents(web(httpx.Response(200, json={"incidents": [incident(1), incident(8), incident(99)]}))[0]).incidents(api.CFG["bbox"])
    assert [i["kind"] for i in a.data["incidents"]] == ["accident", "road_closed", "unknown"] and not any(i["verified_by_us"] for i in a.data["incidents"])
    a = TomTomIncidents(web(httpx.Response(200, json={"incidents": []}))[0]).incidents(api.CFG["bbox"])
    assert a.ok and a.data == {"incidents": [], "note": EMPTY_NOTE}


@pytest.mark.parametrize("reply, state", [
    (httpx.Response(403, text=KEY), "refused"), (httpx.Response(429), "busy"), (httpx.Response(500, text="x"), "unavailable"), (httpx.Response(200, text="<html>"), "unavailable"),
    (httpx.Response(200, json={}), "unavailable"), (httpx.Response(200, json={"flowSegmentData": {"currentSpeed": None}}), "unavailable"), (httpx.Response(200, json=[]), "unavailable"),
    (httpx.ConnectTimeout(f"https://x/?key={KEY}"), "unavailable")])
def test_a_failing_provider_never_raises_and_never_tells_the_key(reply, state):
    for ask in (lambda w: TomTomFlow(w).flow(28.45, 77.03), lambda w: TomTomIncidents(w).incidents(api.CFG["bbox"]), lambda w: GoogleRoutes(w).routes([(28.45, 77.03), (28.46, 77.04)])):
        a = ask(web(reply)[0])
        assert a.state in (state, "nothing") and KEY not in json.dumps(a.public(), default=str)


def test_no_key_means_no_request():
    w, asked = web(httpx.Response(200, json=FLOW), key=None)
    assert TomTomFlow(w).flow(28.45, 77.03).state == "unconfigured" and not asked


def test_own_limits_by_minute_and_day_also_after_a_restart():
    now, shared = [1_800_000_000.0], Memory()
    limit = Limit("t", 2, 3, shared, lambda: now[0])
    assert [limit.allows() for _ in range(3)] == [True, True, False]
    now[0] += 61
    assert [limit.allows(), limit.allows()] == [True, False]
    assert not Limit("t", 2, 3, shared, lambda: now[0]).allows()  # a new process on the same day
    now[0] += 86_400
    assert limit.allows()


@pytest.mark.parametrize("told, seconds", [("public, max-age=0", 0), ("max-age=30", 30), ("no-store, max-age=30", 0), ("", 0), ("private", 0)])
def test_kept_only_as_long_as_the_provider_allows(told, seconds):
    assert may_keep_s(httpx.Headers({"cache-control": told} if told else {})) == seconds
    cache = Memory()
    w, asked = web(lambda r: httpx.Response(200, json=FLOW, headers={"cache-control": told}), cache=cache)
    TomTomFlow(w).flow(28.45, 77.03), TomTomFlow(w).flow(28.45, 77.03)
    assert len(asked) == (1 if seconds else 2) and bool(cache.kept) == bool(seconds) and KEY not in json.dumps(cache.kept)


def test_an_old_incident_list_is_not_handed_out():
    now, answers = [datetime(2026, 12, 28, tzinfo=timezone.utc)], []
    feed = Feed(lambda: answers.pop(0), 300, lambda: now[0])
    assert feed.now() is None
    answers += [Answer("t", "ok", {"incidents": [1]}, asked_at=now[0]), Answer("t", "unavailable", why="down")]
    feed.poll()
    assert feed.now().data == {"incidents": [1]}
    now[0] += timedelta(seconds=299)
    feed.poll()
    assert feed.now().ok  # one failure: the last list, with its own time
    now[0] += timedelta(seconds=2)
    assert (feed.now().state, feed.now().data) == ("unavailable", None)


def test_traffic_is_not_counted_twice():
    assert with_delays(Route("google", 1000, 600, True), [120, 60]) == 600
    assert with_delays(Route("osrm", 1000, 600, False), [120, None, 60]) == 780


def test_google_gives_no_line_to_draw():
    w, asked = web(httpx.Response(200, json={"routes": [{"distanceMeters": 5118, "duration": "884s"}]}))
    a = GoogleRoutes(w).routes([(28.45, 77.03), (28.46, 77.04)])
    assert a.data == [Route("google", 5118, 884.0, True, None)] and "polyline" not in asked[0].headers["x-goog-fieldmask"].lower()


def test_osrm_answers():
    good = {"code": "Ok", "routes": [{"distance": 10, "duration": 2, "geometry": {"coordinates": [[77.0, 28.4], [77.1, 28.5]]}}], "waypoints": [{"location": [77.0, 28.4], "distance": 5.04, "name": ""}] * 2}
    osrm = lambda reply: Osrm("http://osrm", httpx.MockTransport(lambda r: reply))
    a = osrm(httpx.Response(200, json=good)).routes([(28.4, 77.0), (28.5, 77.1)])
    assert a.data["routes"][0].geometry[1] == [77.1, 28.5] and a.data["ends"][0]["away_m"] == 5.0
    assert osrm(httpx.Response(400, json={"code": "NoRoute"})).routes([(28.4, 77.0), (28.5, 77.1)]).state == "nothing"
    assert osrm(httpx.Response(502, text="bad")).nearest(28.4, 77.0).state == "unavailable"


# ---- settings and what may not be there -----------------------------------------

def test_keys_are_hidden_and_both_names_work(tmp_path, monkeypatch):
    for name in ("GOOGLE_MAPS_API_KEY", "Google_Routes_API", "CESIUM_ION_ACCESS_TOKEN", "cesium_ion", "TOMTOM_API_KEY", "HERE_API_KEY", "DATABASE_URL", "POSTGRES_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "a").write_text(f"\ufeffcesium_ion={KEY}\nGoogle_Routes_API={KEY}\nTOMTOM_API_KEY=\n", encoding="utf-8")
    s = Settings(_env_file=tmp_path / "a")
    assert s.google_key.get_secret_value() == s.cesium_token.get_secret_value() == KEY and s.tomtom_key is None and s.here_key is None and s.database() is None
    assert KEY not in repr(s) + str(s.model_dump()) and not s.tomtom_display_approved and not s.tomtom_polling


def test_local_passwords_are_added_once_and_nothing_else_changes(tmp_path):
    path = tmp_path / ".env"
    path.write_text("OTHER=1\nPOSTGRES_USER=mine", encoding="utf-8")
    assert make_missing(path) == ["POSTGRES_DB", "POSTGRES_PASSWORD", "REDIS_PASSWORD"]
    whole = path.read_text(encoding="utf-8")
    assert whole.startswith("OTHER=1\nPOSTGRES_USER=mine\n") and make_missing(path) == [] and path.read_text(encoding="utf-8") == whole


def test_v1_loads_no_ai_or_camera_code():
    code = "import sys; sys.path.insert(0, sys.argv[1]); import v1.api, v1.tracking; print([m for m in ('torch','cv2','ultralytics','transformers') if m in sys.modules])"
    assert subprocess.run([sys.executable, "-c", code, str(SRC)], capture_output=True, text=True, check=True).stdout.strip() == "[]"


def test_docker_is_for_this_computer_only_and_holds_no_password():
    whole = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    ports = re.findall(r'ports: \["([^"]+)"', whole)
    assert len(ports) == 3 and all(p.startswith("127.0.0.1:") for p in ports)
    assert ":latest" not in whole and all(v.startswith("${") for v in re.findall(r"PASSWORD: (.+)", whole))
    assert all(line.endswith("=") for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines() if re.match(r"[A-Z_]*(KEY|TOKEN|PASSWORD|URL)=", line))


# ---- the hospital files ----------------------------------------------------------

SQUARE = [[77.039, 28.438], [77.041, 28.438], [77.041, 28.439], [77.039, 28.439], [77.039, 28.438]]


def files(folder, row=None, feature=None, extra=(), crs=None):
    """One made-up hospital in the shape of the real files."""
    base = dict.fromkeys(["hospital_id", "hospital_name", "campus_lat", "campus_lon", "routing_enabled", "reviewed_on", *H.TEXTS, *H.FILLED_LATER], "")
    base |= {"hospital_id": "H901", "hospital_name": "Test, Hospital", "campus_lat": "28.4385", "campus_lon": "77.0402", "routing_enabled": "False", "reviewed_on": "2026-12-28",
             "gate_status": "unverified", "bed_availability": "unknown", "transfer_acceptance": "unknown"} | (row or {})
    import csv
    with (folder / "Raahi_Gurugram.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, base)
        writer.writeheader()
        writer.writerow(base)
    point = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [77.0402, 28.4385]}, "properties": {"hospital_id": "H901", "hospital_name": "Test, Hospital", "point_type": "campus_only", "routing_enabled": False}}
    (folder / "Raahi_Gurugram.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [point]}), encoding="utf-8")

    def make(n, kind, geometry, **more):
        return {"type": "Feature", "geometry": geometry, "properties": {"hospital_id": "H901", "hospital_name": "Test, Hospital", "feature_type": kind, "source": f"https://www.openstreetmap.org/node/{n}",
                                                                       "reviewed_on": "2026-12-28", "routing_enabled": False, "ambulance_access_verified": False, "notes": "x"} | more}
    all_ = [make(1, "hospital_site", {"type": "Polygon", "coordinates": [SQUARE]}), make(2, "inbound_gate_candidate", {"type": "Point", "coordinates": [77.041, 28.4385]}),
            make(3, "emergency_ward_door", {"type": "Point", "coordinates": [77.0405, 28.4386]}), *extra]
    if feature:
        all_[1]["properties"] |= feature.get("properties", {})
        all_[1]["geometry"] = feature.get("geometry", all_[1]["geometry"])
    whole = {"type": "FeatureCollection", "attribution": "© OpenStreetMap contributors", "features": all_} | ({"crs": {"properties": {"name": crs}}} if crs else {})
    (folder / "Raahi_Access_Review.geojson").write_text(json.dumps(whole), encoding="utf-8")
    return folder


@pytest.mark.parametrize("row", [{"campus_lat": "77.0402", "campus_lon": "28.4385"}, {"campus_lat": "x"}, {"hospital_id": "1"}, {"routing_enabled": "True"}, {"entry_lat": "28.4"}, {"verified_on": "2026-12-28"},
                                 {"contact_url": "javascript:alert(1)"}, {"campus_lat": "28.4386"}])
def test_a_wrong_hospital_file_is_refused(tmp_path, row):
    with pytest.raises(H.Wrong):
        H.read_hospitals(files(tmp_path, row))


BOW = {"type": "Polygon", "coordinates": [[[77.039, 28.438], [77.041, 28.439], [77.041, 28.438], [77.039, 28.439], [77.039, 28.438]]]}


@pytest.mark.parametrize("feature, crs", [
    ({"properties": {"routing_enabled": True}}, None), ({"properties": {"ambulance_access_verified": True}}, None), ({"properties": {"hospital_id": "H999"}}, None), ({"properties": {"feature_type": "cctv"}}, None),
    ({"properties": {"source": "https://example.org/1"}}, None), ({"geometry": {"type": "Point", "coordinates": [28.4385, 77.041]}}, None), ({"geometry": {"type": "Point", "coordinates": [77.10, 28.50]}}, None),
    ({"properties": {"feature_type": "hospital_site"}, "geometry": BOW}, None), ({"properties": {"feature_type": "hospital_site"}}, None), (None, "urn:ogc:def:crs:EPSG::32643")])
def test_a_wrong_access_file_is_refused(tmp_path, feature, crs):
    files(tmp_path, feature=feature, crs=crs)
    with pytest.raises(H.Wrong):
        H.read_features(H.read_hospitals(tmp_path), tmp_path)


def test_the_supplied_files_if_they_are_here():
    if not (H.FILES / "Raahi_Access_Review.geojson").exists():
        pytest.skip("the hospital files are only on the owner's computer")
    homes = H.read_hospitals()
    found = H.read_features(homes)
    assert [h["hospital_id"] for h in homes] == ["H001", "H002", "H003", "H004", "H005"] and len(found) == 18
    assert {f["kind"] for f in found} == set(H.KIND.values())


# ---- the addresses, without a database --------------------------------------------

def client(hub, role="operator"):
    app = FastAPI()

    @app.exception_handler(Refused)
    async def refused(request, error):
        return JSONResponse({"detail": error.detail}, status_code=error.code)

    def user(authorization: str = Header(default="")):
        if not authorization:
            raise Refused(401, "please log in")
        return "somebody", authorization
    api.add(app, user, hub)
    return TestClient(app, headers={"Authorization": role})


class Conf(Settings):
    model_config = {**Settings.model_config, "env_file": None}


def hub(**more):
    return api.Hub(Conf(**{"TOMTOM_API_KEY": KEY, "cesium_ion": "public-token", "osrm_base_url": "http://127.0.0.1:9", **more}))


def test_every_address_needs_a_sign_in():
    c = client(hub(), "")
    paths = [r.path for r in c.app.routes if r.path.startswith("/v1/")]
    assert len(paths) == 17 and {"/v1/map/open/{kind}", "/v1/map/places", "/v1/map/city", "/v1/map/tiles/{z}/{x}/{y}"} <= set(paths)
    for r in (r for r in c.app.routes if r.path.startswith("/v1/")):
        path = r.path.format(hospital_id="H001", kind="mapbox" if "open" in r.path else "entry_gate", name="google", z=12, x=2925, y=1709)
        got = c.post(path, json={"status": "unverified"}) if "POST" in r.methods else c.get(path, params={"origin": "H001", "destination": "H002", "lat": 28.45, "lon": 77.03})
        assert got.status_code == 401, path


def test_without_the_database_it_says_so(monkeypatch):
    monkeypatch.setattr(db, "engine", lambda: (_ for _ in ()).throw(LookupError("the V1 database is not set up")))
    c = client(hub())
    assert c.get("/v1/hospitals").status_code == 503 and c.get("/v1/status").json()["database"]["state"] == "not running"


def test_tomtom_is_not_shown_until_it_is_permitted():
    h = hub()
    w, asked = web(httpx.Response(200, json=FLOW))
    h.tomtom = w
    for path in ("/v1/traffic/flow?lat=28.45&lon=77.03", "/v1/traffic/incidents"):
        got = client(h).get(path).json()
        assert got["state"] == "not_permitted" and got["data"] is None
    assert not asked and client(h, "sending_hospital").get("/v1/traffic/incidents").status_code == 403
    h.config.tomtom_display_approved = True
    assert client(h).get("/v1/traffic/flow?lat=28.45&lon=77.03").json()["data"]["current_kmh"] == 20
    assert client(h).get("/v1/traffic/flow?lat=28.6&lon=77.2").status_code == 422  # Delhi


def test_status_and_map_give_no_private_key():
    c = client(hub(RAAHI_ZERO_COST=False, RAAHI_APPROVED_PROVIDERS="cesium"))
    assert KEY not in c.get("/v1/status").text + c.get("/v1/map/config").text and c.get("/v1/map/config").json()["cesium_token"] == "public-token"


PLACE = lambda i, lat, lon: {"hospital_id": i, "name": i, "campus": {"lat": lat, "lon": lon}}


class Roads:
    def __init__(self, away=5.0, state="ok"):
        self.away, self.state, self.asked = away, state, 0

    def nearest(self, lat, lon, number=1):
        return Answer("osrm", "ok", [{"lat": lat, "lon": lon, "away_m": self.away, "road": "", "nodes": []}])

    def routes(self, points, alternatives=False):
        self.asked += 1
        end = {"lat": 28.4, "lon": 77.0, "away_m": self.away, "road": ""}
        return Answer("osrm", self.state, {"routes": [Route("osrm", 1234.5, 99.6, False, [[77.0, 28.4], [77.1, 28.5]])], "ends": [end, end]} if self.state == "ok" else None, "" if self.state == "ok" else "why")


def test_a_preview_is_always_labelled_and_never_operational():
    a, b, cache, roads = PLACE("H001", 28.4, 77.0), PLACE("H002", 28.5, 77.1), Memory(), Roads(80)
    out = preview.preview(roads, cache, a, b)
    assert out["operational"] is False and "PROTOTYPE" in out["label"] and len(out["warnings"]) == 2 and out["routes"][0]["distance_m"] == 1234
    assert preview.preview(roads, cache, a, b) == out and roads.asked == 1 and preview.preview(roads, cache, b, a) and roads.asked == 2
    assert preview.preview(Roads(400), Memory(), a, b)["routes"] == [] and preview.preview(Roads(state="nothing"), Memory(), a, b)["state"] == "nothing"
    with pytest.raises(Refused) as same:
        preview.preview(roads, cache, a, a)
    with pytest.raises(Refused) as down:
        preview.preview(Roads(state="unavailable"), Memory(), a, b)
    assert (same.value.code, down.value.code) == (422, 503)


# ---- with the database ------------------------------------------------------------

@pytest.fixture
def s():
    """A session whose work is thrown away at the end."""
    try:
        connection = db.engine().connect()
    except Exception as error:
        pytest.skip(f"the V1 database is not running ({type(error).__name__}): backend/scripts/dev.ps1 services")
    whole = connection.begin()
    with Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as made:
        yield made
    whole.rollback()
    connection.close()


def mine(s):
    return next(h for h in H.hospitals(s) if h["hospital_id"] == "H901")


def test_import_twice_gives_one_of_each(s, tmp_path):
    files(tmp_path)
    assert H.load(s, tmp_path) == {"hospitals": 1, "features": 3, "new_hospitals": 1, "new_features": 3}
    files(tmp_path, {"address": "New Street 1"})
    assert H.load(s, tmp_path) == {"hospitals": 1, "features": 3, "new_hospitals": 0, "new_features": 0}
    h = mine(s)
    assert h["address"] == "New Street 1" and (h["campus"]["lat"], h["campus"]["lon"]) == (28.4385, 77.0402) and h["access"] == dict.fromkeys(H.ACCESS_KINDS)
    assert h["bed_availability"] == h["transfer_acceptance"] == "unknown" and h["ambulance_routing"].startswith("disabled")
    f = H.features(s, "H901")
    assert "OpenStreetMap" in f["attribution"] and not any(x["properties"]["routing_enabled"] or x["properties"]["ambulance_access_verified"] for x in f["features"])


def test_search_and_nearby(s, tmp_path):
    H.load(s, files(tmp_path, {"address": "Quite Unusual Road, Gurugram"}))
    ids = lambda **q: [h["hospital_id"] for h in H.hospitals(s, **q)]
    assert ids(search="unusual test") == ["H901"] and ids(search="  ") and ids(search="100%") == [] and ids(search="'; drop table hospitals") == []
    near = H.hospitals(s, near=(28.4385, 77.0402), within_m=50)
    assert [h["hospital_id"] for h in near if h["hospital_id"] == "H901"] and near[0]["straight_line_m"] <= 50


def check(s, kind="entry_gate", who=("op", "operator"), roads=None, **more):
    return H.check_access(s, roads or Roads(), who, "H901", kind, **{"status": "verified", "lat": 28.4384, "lon": 77.0409, "source": "site visit", "verified_on": date(2026, 12, 28), "today": date(2026, 12, 28), **more})


def test_an_operator_verifies_a_gate_and_nothing_else_changes(s, tmp_path):
    H.load(s, files(tmp_path))
    row, warnings = check(s, label="Gate 2")
    assert row["status"] == "verified" and row["version"] == 1 and warnings == []
    h = mine(s)
    assert h["access"]["exit_gate"] is None and not h["routing_enabled"] and h["ambulance_routing"].startswith("disabled") and h["campus"]["lat"] == 28.4385
    H.load(s, tmp_path)  # another import leaves the operator's work alone
    assert mine(s)["access"]["entry_gate"]["label"] == "Gate 2"
    row, _ = check(s, version=1, status="rejected", lat=None, lon=None)
    assert row["status"] == "rejected" and row["verified_on"] is None
    log = s.execute(text("SELECT actor, action, detail FROM audit_logs WHERE target_id = 'H901/entry_gate' ORDER BY id")).all()
    assert [(a, b) for a, b, _ in log] == [("op", "access_verified"), ("op", "access_rejected")] and log[1][2]["before"]["status"] == "verified"


@pytest.mark.parametrize("more, code", [
    ({"who": ("a", "authority")}, 403), ({"who": ("a", "driver")}, 403), ({"kind": "helipad"}, 422), ({"lon": None}, 422), ({"lat": None, "lon": None}, 422), ({"source": " "}, 422), ({"verified_on": None}, 422),
    ({"verified_on": date(2026, 12, 29)}, 422), ({"lat": 28.6, "lon": 77.2}, 422), ({"lat": 28.46, "lon": 77.07}, 422), ({"lat": 28.43861, "lon": 77.04051}, 422), ({"version": 3}, 409), ({"kind": "approach_road", "label": ""}, 422)])
def test_what_an_operator_may_not_enter(s, tmp_path, more, code):
    H.load(s, files(tmp_path))
    with pytest.raises(Refused) as no:
        check(s, **more)
    assert no.value.code == code and mine(s)["access"] == dict.fromkeys(H.ACCESS_KINDS)


def test_a_door_for_people_on_foot_is_never_a_vehicle_gate(s, tmp_path):
    H.load(s, files(tmp_path))
    door = next(f for f in H.features(s, "H901")["features"] if f["properties"]["kind"] == "emergency_ward_entrance")
    assert door["properties"]["on_foot_only"]
    with pytest.raises(Refused):
        check(s, from_feature=door["id"])


def test_far_from_a_road_is_told(s, tmp_path):
    H.load(s, files(tmp_path))
    assert "45 m" in check(s, roads=Roads(45))[1][0]


@pytest.mark.parametrize("sql", [
    "UPDATE hospital_features SET routing_enabled = true", "UPDATE hospital_features SET ambulance_access_verified = true",
    "INSERT INTO hospital_entrances (hospital_id, kind, location, status) VALUES ('H901', 'entry_gate', ST_SetSRID(ST_MakePoint(77, 28.4), 4326), 'verified')",
    "INSERT INTO incidents (kind, source, geometry) VALUES ('accident', 'tomtom', ST_SetSRID(ST_MakePoint(77, 28.4), 4326))",
    "INSERT INTO route_history (provider, geometry, distance_m, duration_s) VALUES ('google', ST_GeomFromText('LINESTRING(77 28, 77 29)', 4326), 1, 1)",
    "INSERT INTO road_closures (geometry, extent, reason, starts_at) VALUES (ST_SetSRID(ST_MakePoint(77, 28.4), 4326), 'full', 'x', now())"])
def test_the_database_itself_refuses(s, tmp_path, sql):
    H.load(s, files(tmp_path))
    with pytest.raises(IntegrityError):
        s.execute(text(sql))


def test_tracking_one_point_once_and_late_points_do_not_move_it_back(s):
    s.execute(text("INSERT INTO ambulances (ambulance_id, kind) VALUES ('TEST-1', 'basic')"))
    s.flush()
    now = datetime(2026, 12, 28, 6, tzinfo=timezone.utc)
    t = Tracker(lambda: Session(s.connection(), join_transaction_mode="create_savepoint"), Memory(), lambda: now)
    at = lambda sec, lat: t.record("TEST-1", lat, 77.04, now + timedelta(seconds=sec), True)
    assert at(-20, 28.44) and not at(-20, 28.44) and at(-60, 28.40)
    assert t.last("TEST-1") == {"lat": 28.44, "lon": 77.04, "recorded_at": "2026-12-28T05:59:40+00:00", "simulated": True, "age_s": 20}
    t.cache = Memory()  # the cache was emptied: the database knows
    assert t.last("TEST-1")["lat"] == 28.44 and t.last("NOBODY") is None
    for bad in (lambda: at(120, 28.44), lambda: at(0, 95), lambda: t.record("TEST-1", 28.4, 77, datetime(2026, 12, 28), True)):
        with pytest.raises(ValueError):
            bad()


def test_spatial_questions(s):
    """Distance, incidents near a route, and a closure across it."""
    metres = s.execute(text("SELECT ST_Distance('SRID=4326;POINT(77.04025 28.43853)'::geography, 'SRID=4326;POINT(77.0728 28.4572)'::geography)")).scalar()
    assert 3700 < metres < 3900
    s.execute(text("INSERT INTO incidents (kind, source, geometry) VALUES ('accident', 'simulated', 'SRID=4326;POINT(77.0501 28.4401)'), ('accident', 'simulated', 'SRID=4326;POINT(77.09 28.5)')"))
    s.execute(text("INSERT INTO road_closures (geometry, extent, reason, verified_by, starts_at) VALUES ('SRID=4326;LINESTRING(77.05 28.43, 77.05 28.45)', 'full', 'test', 'op', now())"))
    route = "'SRID=4326;LINESTRING(77.04 28.44, 77.07 28.44)'"
    assert s.execute(text(f"SELECT count(*) FROM incidents WHERE source = 'simulated' AND ST_DWithin(geometry::geography, {route}::geography, 100)")).scalar() == 1
    assert s.execute(text(f"SELECT count(*) FROM road_closures WHERE reason = 'test' AND ST_Intersects(geometry, {route}::geometry)")).scalar() == 1


def test_the_cache_works_and_is_not_needed():
    if not db.Cache().alive():
        pytest.skip("the cache is not running: backend/scripts/dev.ps1 services")
    c = db.Cache()
    assert c.put("v1:test", {"a": "é"}, 5) and c.get("v1:test") == {"a": "é"}
    c.redis.delete("v1:test:n")
    assert [c.count("v1:test:n", 5), c.count("v1:test:n", 5)] == [1, 2]
    gone = db.Cache("redis://127.0.0.1:9/0")
    assert (gone.get("x"), gone.put("x", 1, 5), gone.count("x", 5), gone.alive()) == (None, False, None, False)
