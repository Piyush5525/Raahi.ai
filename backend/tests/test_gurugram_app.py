"""The whole server on the Gurugram map: ways between the five hospitals, the simulation, and the pages it serves."""
import csv
import itertools
import re

import pytest
from fastapi.testclient import TestClient

import api_run
import city_map
import ways_api
from v1.roads import DATA

pytestmark = pytest.mark.skipif(not (DATA / "roads.graphml").exists(), reason="the Gurugram road map is not on this computer (v1/roads.py)")
USERS = {**api_run.ACCOUNTS, "receiver5": "receiving_hospital"}
IDS = ["H001", "H002", "H003", "H004", "H005"]
FORM = {"priority": "urgent", "reason": "Leg fracture after a fall", "needs": [], "age_group": "adult", "ambulance_type": "basic",
        "receiving_hospital": "H001", "contact_person": "Emergency desk", "staff_confirmed": True}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    patch = pytest.MonkeyPatch()
    patch.setenv("RAAHI_AI", "off")
    patch.setattr(api_run, "demo_passwords", lambda path=None, accounts=None: {name: f"pw-of-{name}" for name in USERS})
    patch.setattr(ways_api, "PER_MINUTE", 100_000)  # it has a test of its own
    app, service = api_run.build(tmp_path_factory.mktemp("gurugram") / "app.db", city="gurugram")
    client, tokens = TestClient(app), {}

    def ask(user, method, path, **more):
        if user and user not in tokens:
            tokens[user] = client.post("/login", json={"username": user, "password": f"pw-of-{user}"}).json()["token"]
        return client.request(method, path, headers={"Authorization": f"Bearer {tokens[user]}"} if user else {}, **more)

    ask.service, ask.client, ask.app = service, client, app
    yield ask
    patch.undo()


def away(a, b):
    return ((a[0] - b[0]) ** 2 * 111_320 ** 2 + (a[1] - b[1]) ** 2 * 97_800 ** 2) ** 0.5


def places():
    return {h["id"]: (h["lat"], h["lon"]) for h in city_map.DEMO["hospitals"]}


def way(ask, a="H001", b="H002"):
    return ask("operator", "GET", f"/v1/routes/compare?origin={a}&destination={b}").json()


def plan(ask, events=(), **more):
    return ask("operator", "POST", "/v1/simulation/plan", json={"origin": "H001", "destination": "H002", "events": list(events), **more})


@pytest.fixture(scope="module")
def drive(world):
    """A simulated vehicle a little way along the best way: (where it is, the segments ahead)."""
    path = [leg["edge"] for leg in plan(world).json()["routes"][0]["legs"]]
    return {"at": {"edge": path[3], "offset": 0, "before": path[:3]}, "current": path[3:]}


def test_the_hospitals_are_the_same_everywhere():
    with (api_run.ROOT / "data" / "hospitals" / "Raahi_Gurugram.csv").open(encoding="utf-8-sig") as handle:
        real = {row["hospital_id"]: (float(row["campus_lat"]), float(row["campus_lon"])) for row in csv.DictReader(handle)}
    assert set(places()) == set(real) == set(IDS)
    assert all(away(places()[i], real[i]) < 200 for i in IDS)


@pytest.mark.parametrize("a,b", list(itertools.permutations(IDS, 2)))
def test_every_direction_has_a_way(world, a, b):
    found = way(world, a, b)
    best = found["routes"][0]
    assert away(best["coords"][0], places()[a]) < 600 and away(best["coords"][-1], places()[b]) < 600
    assert best["eta_low_s"] <= best["eta_s"] <= best["eta_high_s"] and best["metres"] >= away(places()[a], places()[b]) - 1200
    assert max(away(p, q) for p, q in zip(best["coords"], best["coords"][1:])) < 1500  # no jump over houses
    assert found["traffic_included"] is False and found["operational"] is False


def test_wrong_questions_are_refused(world):
    get = lambda q, user="operator": world(user, "GET", f"/v1/routes/compare?{q}").status_code
    assert get("origin=H001&destination=H001") == 422
    assert get("origin=H001&destination=H009") == 404
    assert get("origin=H001&destination=../../x") == 422
    assert get("origin=H001&destination=H002", None) == 401
    assert plan(world, extra=1).status_code == 422
    assert plan(world, [{"id": 1, "kind": "closed", "edge": 9_999_999}]).status_code == 422
    assert plan(world, [{"id": 1, "kind": "earthquake", "edge": 1}]).status_code == 422
    assert plan(world, [{"id": n, "kind": "closed", "edge": 1} for n in range(21)]).status_code == 422
    assert world(None, "POST", "/v1/simulation/plan", json={"origin": "H001", "destination": "H002"}).status_code == 401
    assert world("operator", "GET", "/v1/simulation/road?lat=10&lon=10").status_code == 404


def test_a_route_that_is_not_joined_up_is_refused(world, drive):
    broken = [drive["current"][0], drive["current"][5]]
    assert plan(world, at=drive["at"], current=broken).status_code == 422


def test_simulated_events_follow_the_rules(world, drive):
    edge = drive["current"][len(drive["current"]) // 2]
    told = lambda *kinds: plan(world, [{"id": n, "kind": k, "edge": edge} for n, k in enumerate(kinds)], **drive).json()
    calm, small, unsure, shut, slow = told(), told("accident"), told("unverified"), told("closed"), told("congestion")
    assert calm["advice"] == [] and calm["simulated"] is True
    assert [a["kind"] for a in small["advice"]] == ["warn"] and not small["advice"][0]["confirm"] and small["present"]["eta_s"] > calm["present"]["eta_s"]
    assert [a["kind"] for a in unsure["advice"]] == ["verify"] and unsure["present"]["eta_s"] == calm["present"]["eta_s"]
    assert shut["advice"][0]["kind"] == "reroute" and shut["advice"][0]["confirm"] and shut["present"]["passable"] is False
    assert edge not in [leg["edge"] for leg in shut["routes"][0]["legs"]]
    assert slow["advice"][0]["kind"] in ("faster", "keep") and slow["present"]["eta_s"] > calm["present"]["eta_s"]
    # one delay is never counted twice: the accident is what makes the road slow
    assert told("congestion", "accident")["present"]["eta_s"] == slow["present"]["eta_s"]


def test_a_simulated_closure_is_for_one_direction(world, drive):
    net = world.service.env.engine.router.net
    edge = next(i for i in drive["current"] if any(net.reverse_of(i, j) for j in net.out.get(net.edges[i].v, ())))
    back = next(j for j in net.out[net.edges[edge].v] if net.reverse_of(edge, j))
    assert plan(world, [{"id": 1, "kind": "closed", "edge": back}], **drive).json()["present"]["passable"] is True
    assert plan(world, [{"id": 1, "kind": "closed", "edge": edge}], **drive).json()["present"]["passable"] is False


def test_no_way_is_said_plainly(world, drive):
    net, last = world.service.env.engine.router.net, drive["current"][-1]
    around = [i for i, e in enumerate(net.edges) if e.v == net.edges[last].v]
    said = plan(world, [{"id": n, "kind": "closed", "edge": i} for n, i in enumerate(around)], **drive).json()
    assert said["routes"] == [] and said["advice"][0]["kind"] == "no_route"


def test_the_simulation_changes_nothing_real(world, drive):
    engine, before = world.service.env.engine, way(world)
    speeds, incidents = [s.kmh for s in engine.router.speeds], world("operator", "GET", "/incidents").json()
    for kind in ("closed", "congestion", "works", "accident", "unverified"):
        assert plan(world, [{"id": 1, "kind": kind, "edge": drive["current"][9]}], **drive).status_code == 200
    assert [s.kmh for s in engine.router.speeds] == speeds and engine.board.state() == {} and engine.delays == {}
    assert way(world) == before and world("operator", "GET", "/incidents").json() == incidents


def test_only_a_verified_closure_changes_the_way(world):
    first = way(world)["routes"][0]
    lat, lon = (sum(p[k] for p in first["coords"][len(first["coords"]) // 2:][:2]) / 2 for k in (0, 1))
    sent = world("driver", "POST", "/reports", json={"lat": lat, "lon": lon, "type": "accident", "passability": "closed", "stopped_or_passenger": True})
    assert sent.status_code == 201, sent.text
    asked = way(world)
    assert asked["routes"][0]["coords"] == first["coords"] and asked["advice"][0]["kind"] == "verify"
    case = next(i for i in world("operator", "GET", "/incidents?full=true").json()["incidents"] if i["id"] == sent.json()["incident_id"])
    assert {"choices", "segments", "reports"} <= set(case)
    on = set(first["by"])
    choice = next(c for c in case["choices"] if c["road"] in on)

    def decide(version, action, **more):
        return world("operator", "POST", f"/incidents/{case['id']}/status", json={"action": action, "reason": "officer at the scene", "expected_version": version, **more})

    changed = None
    version = case["version"]
    for direction in choice["directions"]:
        done = decide(version, "close", road=choice["road"], direction=direction["key"])
        assert done.status_code == 200, done.text
        version, now = done.json()["version"], way(world)
        if now["routes"][0]["coords"] != first["coords"]:
            changed = now
            break
    assert changed and changed["advice"][0]["kind"] == "closure_avoided" and changed["closed"]
    assert decide(case["version"], "open").status_code == 409  # an old version never wins
    assert decide(version, "reopen").status_code == 200
    assert way(world)["routes"][0]["coords"] == first["coords"]


def test_who_may_see_the_route_of_a_case(world):
    made = world("sender", "POST", "/api/cases", json=FORM)
    assert made.status_code in (200, 201), made.text
    where = f"/v1/cases/{made.json()['id']}/route"
    assert world("sender", "GET", where).json()["coords"] == []  # no ambulance yet
    assert world("receiver", "POST", f"/api/cases/{made.json()['id']}/answer", json={"answer": "accepted"}).status_code == 200
    assert world("dispatcher", "POST", f"/api/cases/{made.json()['id']}/assign", json={"ambulance_id": "AMB-01"}).status_code == 200
    for user in ("sender", "receiver", "dispatcher", "driver"):
        seen = world(user, "GET", where)
        assert seen.status_code == 200 and len(seen.json()["coords"]) > 5, user
        assert made.json()["patient_code"] not in seen.text and "fracture" not in seen.text
        assert {p["level"] for p in seen.json()["traffic"]["parts"]} == {"unknown"}, user  # no live speed here: never green
        assert seen.json()["traffic"]["simulated"] is False
    for user in ("receiver2", "driver2", "operator", "authority"):
        assert world(user, "GET", where).status_code in (403, 404), user
    assert world(None, "GET", where).status_code == 401


def test_roles_are_kept_by_the_server(world):
    assert world("operator", "POST", "/api/cases", json=FORM).status_code == 403
    assert world("driver", "POST", "/api/cases", json=FORM).status_code == 403
    assert world("sender", "GET", "/incidents").status_code == 403
    assert world("driver", "GET", "/api/ambulances").status_code == 403
    assert world("receiver", "GET", "/api/alerts").status_code == 403
    assert world("authority", "GET", "/api/alerts").status_code == 200


def test_too_many_questions(world, monkeypatch):
    monkeypatch.setattr(ways_api, "PER_MINUTE", 3)
    codes = [world("driver4", "GET", "/v1/simulation/road?lat=28.4572&lon=77.0728").status_code for _ in range(5)]
    assert codes[-1] == 429 and 429 not in codes[:3]


def test_no_place_name_in_a_script_nobody_here_reads(world):
    assert all(city_map.READABLE.search(name) for name, _ in world.service.env.places())


built = pytest.mark.skipif(not (api_run.NEW_WEB and (api_run.NEW_WEB / "index.html").exists()), reason="the new screens are not built")


@built
def test_the_pages(world):
    page = world.client.get("/")
    rules = page.headers["content-security-policy"]  # zero-cost mode: the browser may ask this server and nobody else
    assert page.status_code == 200 and 'id="root"' in page.text and page.headers["cache-control"] == "no-cache"
    assert "http" not in rules and "'unsafe-eval'" not in rules and "script-src 'self' 'wasm-unsafe-eval'" in rules
    script = re.search(r'src="\./(assets/[^"]+\.js)"', page.text).group(1)
    assert "immutable" in world.client.get(f"/{script}").headers["cache-control"]
    for old in ("/classic/", "/ops/", "/drive/", "/gurugram/"):
        kept = world.client.get(old)
        assert kept.status_code == 200 and "api.mapbox.com" not in kept.headers["content-security-policy"], old
    for bad in ("/../.env", "/%2e%2e/%2e%2e/.env", "/.env", "/src/App.tsx"):
        assert world.client.get(bad).status_code == 404, bad


@built
def test_no_secret_in_the_built_pages():
    env = api_run.ENV.read_text(encoding="utf-8-sig") if api_run.ENV.exists() else ""
    ours = [v.strip() for k, v in re.findall(r"^(\w*(?:PASSWORD|SECRET|KEY|TOKEN|DATABASE_URL)\w*)=(.+)$", env, re.MULTILINE) if len(v.strip()) >= 8 and not v.strip().startswith("pk.")]
    for file in api_run.NEW_WEB.rglob("*"):
        if file.suffix in (".js", ".html", ".css", ".json"):
            text = file.read_text(encoding="utf-8")
            assert not re.search(r"\bsk\.ey[\w-]{20}", text), f"a secret Mapbox key in {file.name}"
            assert not any(value in text for value in ours), f"a value of backend/.env in {file.name}"
