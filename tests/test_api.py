"""Backend rules on a FICTIONAL map. Expected results written before the backend.

The road: main A(0,0) - B(500,0) - C(1000,0) - D(1500,0), two-way; north loop B - E(500,300) - F(1000,300) - C.
All 36 km/h. Road ids are "A-B", "B-C", ... (directed).
"""
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString
from starlette.websockets import WebSocketDisconnect

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from api_app import create_app  # noqa: E402
from api_service import Environment, Service  # noqa: E402
from api_store import Store  # noqa: E402
from eta_network import Edge, Network  # noqa: E402
from route_engine import Engine, Router, Speed  # noqa: E402

XY = {"A": (0, 0), "B": (500, 0), "C": (1000, 0), "D": (1500, 0), "E": (500, 300), "F": (1000, 300)}
LAT, LON = 28.6, 77.2
EAST = 111_320 * math.cos(math.radians(LAT))
START = datetime(2026, 12, 23, 6, 0, tzinfo=timezone.utc)
PASSWORDS = {"driver1": "d1-secret-pass", "driver2": "d2-secret-pass", "op1": "o1-secret-pass",
             "op2": "o2-secret-pass", "auth1": "a1-secret-pass"}


def latlon(node_or_xy):
    x, y = XY[node_or_xy] if isinstance(node_or_xy, str) else node_or_xy
    return {"lat": LAT + y / 111_320, "lon": LON + x / EAST}


class Fictional(Environment):
    def __init__(self):
        edges = []
        for a, b in ("AB", "BC", "CD", "BE", "EF", "FC"):
            name = "Main Road" if a + b in ("AB", "BC", "CD") else "North Road"
            for u, v in ((a, b), (b, a)):
                edges.append(Edge(u, v, LineString([XY[u], XY[v]]), "primary", name))
        network = Network(edges)
        self.engine = Engine(Router(network, [Speed(36, 36, 36, "d assumption")] * len(edges)),
                             centre=(750, 0), radius_m=3000)

    def xy(self, lat, lon):
        return (lon - LON) * EAST, (lat - LAT) * 111_320

    def latlon(self, x, y):
        return LAT + y / 111_320, LON + x / EAST

    def hospitals(self):
        return [{"name": "Fictional Hospital", **latlon("D")}]


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self):
        return self.now

    def tick(self, seconds=1):
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def world(tmp_path):
    clock = Clock()
    store = Store(tmp_path / "raahi.db")
    service = Service(Fictional(), store, clock)
    for name, password in PASSWORDS.items():
        role = "driver" if name.startswith("driver") else "operator" if name.startswith("op") else "authority"
        service.create_user(name, password, role)
    client = TestClient(create_app(service))

    class World:
        def __init__(self):
            self.clock, self.store, self.service, self.client = clock, store, service, client
            self.tokens = {}

        def headers(self, user):
            if user not in self.tokens:
                reply = client.post("/login", json={"username": user, "password": PASSWORDS[user]})
                assert reply.status_code == 200, reply.text
                self.tokens[user] = reply.json()["token"]
            return {"Authorization": f"Bearer {self.tokens[user]}"}

        def get(self, user, path):
            return client.get(path, headers=self.headers(user))

        def post(self, user, path, body=None):
            clock.tick()
            return client.post(path, json=body or {}, headers=self.headers(user))

        def trip(self, user="driver1", origin="A", to="D"):
            reply = self.post(user, "/trips", {"origin": latlon(origin), "destination": latlon(to)})
            assert reply.status_code == 201, reply.text
            return reply.json()

        def state(self, trip_id, user="driver1"):
            return self.get(user, f"/trips/{trip_id}").json()

        def at(self, trip_id, x, y=0, user="driver1"):
            self.seq = getattr(self, "seq", 0) + 1
            reply = self.post(user, f"/trips/{trip_id}/location", {**latlon((x, y)), "seq": self.seq})
            assert reply.status_code == 200, reply.text
            return reply.json()

        def report(self, user="driver2", road="B-C", passability="closed", where=(750, 0), direction="E", **extra):
            body = {**latlon(where), "type": "accident", "passability": passability, "direction": direction,
                    "road_id": road, "stopped_or_passenger": True, **extra}
            reply = self.post(user, "/reports", body)
            assert reply.status_code == 201, reply.text
            return reply.json()

        def incident(self, incident_id, user="op1"):
            return self.get(user, f"/incidents/{incident_id}").json()

        def decide(self, incident_id, action, user="op1", version=None, reason="checked by phone"):
            if version is None:
                version = self.incident(incident_id)["version"]
            return self.post(user, f"/incidents/{incident_id}/status",
                             {"action": action, "reason": reason, "expected_version": version,
                              **(self.choice(incident_id) if action in ("close", "partial") else {})})

        def choice(self, incident_id):
            """What the operator must now pick: here the road and direction the report is about."""
            about = self.incident(incident_id)["segments"]
            return {"road": about[0]["road"], "direction": about[0]["heading"]} if about else {}

        def closed_report(self, **kwargs):
            """A report that an operator then closes. Returns the incident id."""
            incident = self.report(**kwargs)["incident_id"]
            assert self.decide(incident, "close").status_code == 200
            return incident

    return World()


def roads(state):
    """The route as node letters, from its coordinates."""
    if not state["route"]:
        return None
    out = ""
    for lat, lon in state["route"]["coords"]:
        x, y = (lon - LON) * EAST, (lat - LAT) * 111_320
        letter = next((k for k, v in XY.items() if math.dist(v, (x, y)) < 5), "")
        if letter and not out.endswith(letter):
            out += letter
    return out


def kinds(state):
    return [a["kind"] for a in state["alerts"]]


# ---- access ----------------------------------------------------------------

def test_health_needs_no_login_and_everything_else_does(world):
    assert world.client.get("/health").status_code == 200
    for path in ("/incidents", "/trips/x", "/hospitals"):
        assert world.client.get(path).status_code == 401
    assert world.client.post("/reports", json={}).status_code == 401


def test_wrong_password_is_refused_and_repeated_tries_are_slowed(world):
    codes = [world.client.post("/login", json={"username": "op1", "password": "wrong-guess"}).status_code
             for _ in range(8)]
    assert codes[0] == 401 and codes[-1] == 429


def test_passwords_are_stored_hashed(world):
    stored = world.store.dump_users()
    assert stored and all(p not in str(stored) for p in PASSWORDS.values())


def test_users_see_only_their_own_trips(world):
    trip = world.trip()
    assert world.get("driver2", f"/trips/{trip['id']}").status_code == 404
    assert world.get("op1", f"/trips/{trip['id']}").status_code == 404
    assert world.post("driver2", f"/trips/{trip['id']}/end").status_code == 404


def test_driver_cannot_take_operator_actions(world):
    incident = world.report()["incident_id"]
    assert world.post("driver1", f"/incidents/{incident}/status",
                      {"action": "close", "reason": "because", "expected_version": 1}).status_code == 403
    assert world.get("driver1", "/incidents").status_code == 403
    assert world.incident(incident)["road_state"] == "warning"


def test_app_reporter_cannot_pose_as_operator(world):
    reply = world.report(source_type="operator", source_id="op1")
    shown = world.incident(reply["incident_id"])["reports"][0]
    assert shown["source_type"] == "app_user" and shown["source_id"] == "driver2"


def test_report_needs_stopped_vehicle_or_passenger(world):
    body = {**latlon((750, 0)), "type": "accident", "passability": "closed", "direction": "E"}
    assert world.post("driver1", "/reports", body).status_code == 422


def test_bad_input_is_refused(world):
    for body in ({"origin": {"lat": 999, "lon": 0}, "destination": latlon("D")}, {"origin": latlon("A")}):
        assert world.post("driver1", "/trips", body).status_code == 422
    reply = world.post("driver1", "/trips", {"origin": latlon("A"), "destination": {"lat": 29.9, "lon": 77.2}})
    assert reply.status_code == 422 and "not supported" in reply.text


# ---- trips and road status -------------------------------------------------

def test_normal_trip(world):
    trip = world.trip()
    assert roads(trip) == "ABCD" and trip["route"]["version"] == 1
    assert trip["route"]["label"] == "estimate, not validated for ambulances"
    assert world.at(trip["id"], 700)["route"]["version"] == 1
    assert world.at(trip["id"], 1100)["route"]["version"] == 1
    assert world.at(trip["id"], 1490)["arrived"]


def test_app_report_only_warns(world):
    trip = world.trip()
    world.report()
    state = world.state(trip["id"])
    assert state["route"]["version"] == 1 and roads(state) == "ABCD" and "warning" in kinds(state)


def test_operator_closure_reroutes(world):
    trip = world.trip()
    world.closed_report()
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD" and state["route"]["version"] == 2 and "route_changed" in kinds(state)


def test_closure_behind_and_opposite_side_change_nothing(world):
    trip = world.trip()
    world.at(trip["id"], 700)
    world.closed_report(road="A-B", where=(250, 0))
    world.closed_report(road="C-B", where=(750, 0), direction="W", user="driver1")
    state = world.state(trip["id"])
    assert state["route"]["version"] == 1 and "warning" not in kinds(state)


def test_closure_on_the_road_being_driven_means_no_route(world):
    trip = world.trip()
    world.at(trip["id"], 600)
    world.closed_report(where=(900, 0))
    state = world.state(trip["id"])
    assert state["route"] is None and "no_route" in kinds(state) and "no legal route" in state["message"]


def test_no_legal_route_and_reopening(world):
    trip = world.trip()
    first = world.closed_report()
    second = world.closed_report(road="B-E", where=(500, 150), direction="N")
    assert world.state(trip["id"])["route"] is None
    assert world.decide(second, "reopen").status_code == 200
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD"
    assert world.decide(first, "reopen").status_code == 200
    state = world.state(trip["id"])
    assert roads(state) == "ABEFCD" and state["offer"] is None          # one check is not enough to change for time
    assert roads(world.trip("driver2")) == "ABCD"


def test_a_faster_route_is_offered_for_one_report_then_accepted(world):
    trip = world.trip()
    world.report(passability="partial")
    state = world.at(trip["id"], 100)
    assert state["offer"] and state["route"]["version"] == 1              # offered, not applied
    reply = world.post("driver1", f"/trips/{trip['id']}/detour", {"offer_id": state["offer"]["id"], "accept": True})
    assert reply.status_code == 200 and reply.json()["route"]["version"] == 2 and roads(reply.json()) != "ABCD"
    again = world.post("driver1", f"/trips/{trip['id']}/detour", {"offer_id": state["offer"]["id"], "accept": True})
    assert again.status_code == 409


def test_a_rejected_offer_is_not_made_again(world):
    trip = world.trip()
    world.report(passability="partial")
    state = world.at(trip["id"], 100)
    reply = world.post("driver1", f"/trips/{trip['id']}/detour", {"offer_id": state["offer"]["id"], "accept": False})
    assert reply.status_code == 200 and reply.json()["offer"] is None and reply.json()["route"]["version"] == 1
    for x in (150, 200, 250):
        world.clock.tick(31)
        assert world.at(trip["id"], x)["offer"] is None


# ---- operators -------------------------------------------------------------

def test_every_decision_needs_a_reason_and_is_audited(world):
    incident = world.report()["incident_id"]
    assert world.decide(incident, "close", reason="  ").status_code == 422
    assert world.decide(incident, "close", reason="police confirmed").status_code == 200
    entry = world.incident(incident)["audit"][-1]
    assert (entry["actor"], entry["action"], entry["reason"]) == ("op1", "close", "police confirmed")


def test_two_operators_conflict(world):
    incident = world.report()["incident_id"]
    seen = world.incident(incident)["version"]
    assert world.decide(incident, "close", "op1", seen).status_code == 200
    late = world.decide(incident, "open", "op2", seen)
    assert late.status_code == 409 and late.json()["detail"]["latest_version"] > seen
    assert world.incident(incident)["road_state"] == "closed"


def test_only_reopening_lifts_a_closure(world):
    incident = world.closed_report()
    for action in ("open", "partial", "uncertain"):
        assert world.decide(incident, action).status_code == 422
    world.report(passability="open")                                     # somebody says it is fine
    world.clock.tick(48 * 3600)                                          # and days go by
    world.tokens.clear()
    assert world.incident(incident)["road_state"] == "closed"
    assert world.decide(incident, "reopen").status_code == 200
    assert world.incident(incident)["road_state"] == "clear"


def test_old_unverified_report_stops_warning(world):
    trip = world.trip()
    world.report()
    world.clock.tick(3 * 3600)
    world.tokens.clear()
    assert "warning" not in kinds(world.state(trip["id"]))


def test_closing_needs_a_road_segment(world):
    incident = world.report(road=None, where=(750, 120))["incident_id"]   # 120 m from any road
    assert world.decide(incident, "close").status_code == 422


def test_duplicate_report_does_not_add_alerts(world):
    trip = world.trip()
    world.report(report_id="same-1")
    before = world.state(trip["id"])["alerts"]
    reply = world.post("driver2", "/reports", {**latlon((750, 0)), "type": "accident", "passability": "closed",
                                               "direction": "E", "road_id": "B-C", "report_id": "same-1",
                                               "stopped_or_passenger": True})
    assert reply.status_code == 200 and reply.json()["status"] == "duplicate"
    assert world.state(trip["id"])["alerts"] == before


def test_late_report_does_not_undo_a_reopening(world):
    trip = world.trip()
    early = world.clock.now.isoformat()
    incident = world.closed_report()
    world.decide(incident, "reopen")
    version = world.state(trip["id"])["route"]["version"]
    world.report(observed_at=early)                                      # seen before the reopening, sent late
    state = world.state(trip["id"])
    assert world.incident(incident)["road_state"] == "clear" and state["route"]["version"] == version


def test_camera_result_only_warns(world):
    trip = world.trip()
    site = {"camera_id": "cam-1", **latlon((750, 0)), "road_id": "B-C", "direction": "E"}
    world.service.camera(site, {"status": "suspected_closed", "unusual_stop": []})
    state = world.state(trip["id"])
    assert state["route"]["version"] == 1 and "warning" in kinds(state)


# ---- ending a trip, reconnecting, events -----------------------------------

def test_end_of_trip_deletes_the_track_and_refuses_locations(world):
    trip = world.trip()
    world.at(trip["id"], 100)
    world.at(trip["id"], 200)
    assert world.store.track_size(trip["id"]) == 2
    assert world.post("driver1", f"/trips/{trip['id']}/end").status_code == 200
    assert world.store.track_size(trip["id"]) == 0
    assert world.post("driver1", f"/trips/{trip['id']}/location", {**latlon((300, 0)), "seq": 99}).status_code == 409
    world.closed_report()                                                # an old alert arrives afterwards
    state = world.state(trip["id"])
    assert state["status"] == "ended" and state["route"] is None and state["alerts"] == [] \
        and state["position"] is None


def test_old_location_is_ignored(world):
    trip = world.trip()
    body = {**latlon((700, 0)), "seq": 5}
    world.post("driver1", f"/trips/{trip['id']}/location", body)
    state = world.post("driver1", f"/trips/{trip['id']}/location", {**latlon((100, 0)), "seq": 4}).json()
    assert state["position"]["lon"] == pytest.approx(body["lon"], abs=1e-5)


def test_gps_lost_then_closure_withdraws_the_route(world):
    trip = world.trip()
    world.at(trip["id"], 200)
    lost = world.post("driver1", f"/trips/{trip['id']}/location", {"gps_lost": True, "seq": 50}).json()
    assert lost["gps_ok"] is False
    world.clock.tick(61)  # past the time a route is still given from the last known position
    world.closed_report()
    state = world.state(trip["id"])
    assert state["route"] is None and "no_route" in kinds(state)
    world.seq = 50
    back = world.at(trip["id"], 300)
    assert back["gps_ok"] and roads(back) == "ABEFCD"


def next_state(socket):
    """The next trip state, skipping heartbeats."""
    message = socket.receive_json()
    while "ping" in message:
        message = socket.receive_json()
    return message


def test_websocket_gives_latest_state_and_stable_alert_ids(world):
    trip = world.trip()
    token = world.headers("driver1")["Authorization"].split()[1]
    with world.client.websocket_connect(f"/trips/{trip['id']}/events") as socket:
        socket.send_json({"token": token})
        first = next_state(socket)
        assert first["route"]["version"] == 1
        world.closed_report()
        second = next_state(socket)
        while second["route"]["version"] == 1:
            second = next_state(socket)
    with world.client.websocket_connect(f"/trips/{trip['id']}/events") as socket:   # connection restored
        socket.send_json({"token": token})
        again = next_state(socket)
    assert again["route"]["version"] == second["route"]["version"] == 2
    assert [a["id"] for a in again["alerts"]] == [a["id"] for a in second["alerts"]]


def test_websocket_refuses_other_users(world):
    from starlette.websockets import WebSocketDisconnect

    trip = world.trip()
    token = world.headers("driver2")["Authorization"].split()[1]
    with pytest.raises(WebSocketDisconnect):
        with world.client.websocket_connect(f"/trips/{trip['id']}/events") as socket:
            socket.send_json({"token": token})
            socket.receive_json()


def test_state_survives_a_restart(world, tmp_path):
    incident = world.closed_report()
    again = Service(Fictional(), Store(tmp_path / "raahi.db"), world.clock)
    client = TestClient(create_app(again))
    token = client.post("/login", json={"username": "op1", "password": PASSWORDS["op1"]}).json()["token"]
    shown = client.get(f"/incidents/{incident}", headers={"Authorization": f"Bearer {token}"}).json()
    assert shown["road_state"] == "closed"


def test_hospitals_say_what_they_do_not_know(world):
    reply = world.get("driver1", "/hospitals").json()
    assert reply["hospitals"][0]["name"] == "Fictional Hospital" and "beds" in reply["note"]


# ---- found on review (expected results written before the fixes) -------------------------------------------

def test_gps_back_further_on_plans_from_there_not_from_the_old_position(world):
    trip = world.trip()
    world.at(trip["id"], 100)
    world.at(trip["id"], 200)
    world.post("driver1", f"/trips/{trip['id']}/location", {"gps_lost": True, "seq": 50})
    world.clock.tick(61)
    world.closed_report()                                        # B-C closes; the route is withdrawn
    world.seq = 50
    state = world.at(trip["id"], 1200)                           # it had already driven past
    assert roads(state) == "CD" and state["route"] is not None


def test_report_cannot_name_a_road_far_from_itself(world):
    body = {**latlon((250, 0)), "type": "accident", "passability": "closed", "direction": "E", "road_id": "C-D",
            "stopped_or_passenger": True}
    assert world.post("driver1", "/reports", body).status_code == 422


def test_trip_starting_at_the_destination_has_arrived(world):
    trip = world.trip(origin="D", to="D")
    assert trip["arrived"] and trip["route"] is None and trip["alerts"] == []


def test_the_later_of_two_decisions_wins_even_in_the_same_instant(world):
    incident = world.report(passability="partial")["incident_id"]
    for action in ("partial", "open"):
        assert world.service.decide("op1", "operator", incident, action, "seen on camera",
                                    world.service.version_of(world.service.find(incident)),
                                    **(world.choice(incident) if action == "partial" else {}))
    assert world.incident(incident)["road_state"] == "clear"


def test_websocket_closes_when_the_login_expires(world):
    from starlette.websockets import WebSocketDisconnect

    trip = world.trip()
    token = world.headers("driver1")["Authorization"].split()[1]
    with pytest.raises(WebSocketDisconnect):
        with world.client.websocket_connect(f"/trips/{trip['id']}/events") as socket:
            socket.send_json({"token": token})
            next_state(socket)
            world.clock.tick(13 * 3600)
            next_state(socket)
            next_state(socket)


def test_incident_says_what_the_operator_last_decided(world):
    incident = world.report(passability="open")["incident_id"]
    assert world.incident(incident)["decision"] is None          # nobody has confirmed anything
    assert world.decide(incident, "request_evidence").status_code == 200
    assert world.incident(incident)["decision"] is None
    assert world.decide(incident, "open").status_code == 200
    assert world.incident(incident)["decision"] == "open"


def test_a_new_trip_ends_the_drivers_earlier_one(world):
    first = world.trip()
    world.at(first["id"], 100)
    second = world.trip()
    assert world.state(first["id"])["status"] == "ended"
    assert world.state(second["id"])["status"] == "active"
    assert world.store.track_size(first["id"]) == 0
    other = world.trip(user="driver2")                            # another driver's trip is left alone
    assert world.state(second["id"])["status"] == "active" and world.state(other["id"], "driver2")["status"] == "active"


def test_websocket_refuses_a_binary_message(world):
    trip = world.trip()
    for first in (None, world.headers("driver1")["Authorization"].split()[1]):   # before and after signing in
        with pytest.raises(WebSocketDisconnect) as closed:
            with world.client.websocket_connect(f"/trips/{trip['id']}/events") as socket:
                if first:
                    socket.send_json({"token": first})
                    next_state(socket)
                socket.send_bytes(b"junk")
                while True:
                    socket.receive_json()
        assert closed.value.code == 1008


def test_trip_starts_are_rate_limited(world):
    for _ in range(30):
        world.trip()
    body = {"origin": latlon("A"), "destination": latlon("D")}
    assert world.post("driver1", "/trips", body).status_code == 429
    world.clock.tick(61)
    assert world.post("driver1", "/trips", body).status_code == 201


def test_old_login_failures_are_forgotten(world):
    for n in range(20):
        world.client.post("/login", json={"username": f"nobody{n}", "password": "x"})
    world.clock.tick(61)
    world.client.post("/login", json={"username": "nobody", "password": "x"})
    assert list(world.service.failures) == ["nobody"]


def test_one_trip_moving_does_not_wake_the_other_streams(world):
    first, second = world.trip(), world.trip(user="driver2")
    before = world.service.stamp(first["id"])
    world.at(second["id"], 100, user="driver2")
    assert world.service.stamp(first["id"]) == before
    world.at(first["id"], 100)
    moved = world.service.stamp(first["id"])
    assert moved != before
    world.closed_report(user="op2")
    assert world.service.stamp(first["id"]) != moved
