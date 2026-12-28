"""Every rule of the backend: who may do what, incidents, road status, trips. The web layer only calls this.

Incidents come from System 5 (worked out again from stored events), road status goes to the routing board,
camera results come from System 2. ETAs are estimates, not validated for ambulances.
"""
import hashlib
import hmac
import math
import re
import secrets
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from shapely.geometry import Point

sys.path.append(str(Path(__file__).resolve().parents[2] / "ML" / "src"))  # the AI readers
from eta_network import turn
from incidents import Desk
from report_form import Gazetteer, read
from report_reader import MAX_TEXT, Off
from reports_camera import CameraReporter
from route_engine import CLEAR, CLOSED, ETA_LABEL, NOT_SUPPORTED, PARTIAL, WARNING, Trip, Update
from route_map import HOSPITAL_NOTE, incident_state, segments_near
from traffic import Traffic

ROLES = ("driver", "operator", "authority", "sending_hospital", "receiving_hospital", "ambulance_service")
DECIDERS = ("operator", "authority")
ACTIONS = ("request_evidence", "open", "partial", "closed", "close", "uncertain", "reopen")
SESSION_S = 12 * 3600
LOGIN_TRIES, LOGIN_WINDOW_S = 5, 60  # wrong passwords for one user name
ADDRESS_TRIES = 20  # ... and from one device in the same time, whatever names it tries
REPORTS_PER_MINUTE = 10
READS_PER_MINUTE = 10
NO_HELPER = "the AI helper is not available; fill the form yourself"
TRIPS_PER_MINUTE = 30
ON_ROUTE_M, LOOK_AHEAD_M, ARRIVE_M = 40, 800, 30
LANDMARK_M = 150  # a mapped place this close may name the end of a road section
UNNAMED = "unnamed road"
TOWARDS_DEG, TOWARDS_MIN_M = 45, 300  # ASSUMPTION: "towards AIIMS" if the road heads within this of it, from this far
NEAREST = 8  # how many hospitals and clinics get a road distance and time
CLINIC = re.compile(r"clinic|dispensary|health cent|diagnostic", re.IGNORECASE)  # by name only (ASSUMPTION)
NAMED_ROAD_M = 100  # a report may name a road only if it is this close to it
SAME_ROAD_M = 15  # a road in the direction of travel counts only if it is this close to being the nearest road
WRONG_WAY = ("moving against a one-way road: stop when it is safe. No route is given until the vehicle faces a "
             "direction it may legally drive")
MAP_CHANGED = "the road map changed while the server was down: keep driving and a new route will follow"
SOURCE = {"driver": "app_user", "operator": "operator", "authority": "authority"}


class Refused(Exception):
    def __init__(self, code, detail):
        super().__init__(str(detail))
        self.code, self.detail = code, detail


class Environment:
    """The map the service runs on. Subclasses give: engine, xy, latlon, hospitals."""

    def segments(self, lat, lon, direction, road_id=None):
        return segments_near(self.engine.router.net, self.xy(lat, lon), direction, road_id)

    def refresh(self, now):
        """New base speeds, if this map has any just now."""

    def recent(self):
        """edge -> (Speed, when its newest bus passed): measured in the last minutes."""
        return {}

    def places(self):
        """(name, xy) of mapped places, if this map has them."""
        return []

    def landmark(self):
        """(name, xy) of the one place everybody steers by, to say which way a road goes. None if there is none."""
        return None


def utcnow():
    return datetime.now(timezone.utc)


def scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)


class Service:
    def __init__(self, env, store, clock=utcnow, reader=None):
        self.env, self.store, self.clock = env, store, clock
        self.reader, self.gazetteer, self.read_times = reader or Off(), None, {}
        self.ai_texts = {}  # report_id -> what the person typed, when the reader filled the form from it
        self.lock = threading.RLock()
        self.desk = Desk()
        self.decisions = []  # operator decisions: action, report_id, at, actor
        self.trips = {}
        self.wrong_from = {}  # device address -> times of its wrong passwords
        self.failures, self.report_times, self.trip_times = {}, {}, {}
        # starts from the clock, so that after a restart a screen does not take new states for old ones
        self.revision, self.synced_at, self.road = int(clock().timestamp() * 1000), None, None
        self.moves = 0  # revisions that changed one trip's position and nothing else
        self.traffic, self.traffic_on = Traffic(env.engine.router.speeds), False
        env.engine.delays, env.engine.live, env.engine.slow = {}, set(), set()
        self.incidents = []
        self.cameras = {}
        self.gate_versions, self.map_mark = {}, None
        self.gate_alerts, self.alerted = {}, set()  # locked gates that left a trip without a route
        env.engine.marks = {}
        for kind, payload in store.events():
            self._apply(kind, payload)
        self._resume()
        store.drop_orphan_tracks()
        self.sync(force=True)  # closures and gates are looked at again before anything is served

    # ---- trips that outlive the server ----------------------------------------

    def _map_mark(self):
        if self.map_mark is None:
            edges = self.env.engine.router.net.edges
            text = ";".join(f"{e.u},{e.v},{e.length:.0f}" for e in edges)
            self.map_mark = hashlib.sha256(text.encode()).hexdigest()[:16]
        return self.map_mark

    def _save(self, trip_id):
        record = self.trips.get(trip_id)
        if not record or record["status"] != "active":
            return
        trip, node = record["trip"], self.env.engine.router.node_xy
        self._remember(record)
        if trip.decision and trip.decision["id"] > record.get("logged", 0):
            record["logged"] = trip.decision["id"]
            self.store.add_event("reroute", {**trip.decision, "trip_id": trip_id, "at": self.clock().isoformat()})
        data = {k: record[k] for k in ("owner", "seq", "position", "arrived")}
        data["change"], data["logged"] = record.get("change"), record.get("logged", 0)
        data.update(seen=record.get("seen"), lost_at=record.get("lost_at"))
        data.update(map=self._map_mark(), ends=[node[trip.origin], node[trip.goal]], trip=trip.snapshot())
        for gate_id in trip.locked_by:  # tell the operator, once for each gate and trip
            if (gate_id, trip_id) not in self.alerted:
                alert = {"gate_id": gate_id, "trip_id": trip_id, "at": self.clock().isoformat()}
                self.store.add_event("gate_alert", alert)
                self._apply("gate_alert", alert)
        self.store.save_trip(trip_id, self.clock().timestamp(), data)

    def _remember(self, record):
        """For the driver: why the route just changed and by how much, compared with the one last saved. Only
        what is known: a closed road or a locked gate on the old route, and the time it would have taken."""
        trip, engine = record["trip"], self.env.engine
        path, offset = trip.ahead()
        before = record.get("ahead")
        record["ahead"] = (trip.version, list(path), offset) if trip.route else None
        if not before or before[0] == trip.version or not trip.route:
            return
        _, old, at = before
        state, net = engine.board.state(), engine.router.net
        closed = [i for i in old if state.get(i, ("",))[0] == CLOSED]
        locked = [g for g in engine.gates_ahead(old, at) if engine.locked(g)]
        if closed:
            cause, road = "closed", net.edges[closed[0]].name
        elif locked:
            cause, road = "locked_gate", engine.gates[locked[0]].label or engine.gates[locked[0]].road
        else:
            record["change"] = None
            return
        new_s, old_s = engine.time_of(path, offset, state)[0], engine.time_of(old, at, state)[0]
        record["change"] = {"version": trip.version, "cause": cause, "road": road, "delta_s": round(new_s - old_s),
                            "old_s": round(old_s), "new_s": round(new_s)}
        trip.decide("closed", cause=cause, road=road, old_s=round(old_s), new_s=round(new_s))

    def _resume(self):
        """Active trips as they were saved. One left untouched for longer than a login lasts is ended."""
        now, engine = self.clock().timestamp(), self.env.engine
        for trip_id, saved_at, data in self.store.saved_trips():
            kept, held = data["trip"], None
            if now - saved_at <= SESSION_S and data["map"] != self._map_mark():  # edge numbers mean nothing now
                ends = [engine.snap(tuple(xy)) for xy in data["ends"]]
                if None not in ends:
                    kept = {**kept, "origin": ends[0], "goal": ends[1], "route": None, "offer": None, "driven": [],
                            "offset": 0.0, "at": 0, "rejected": [], "held": True, "message": MAP_CHANGED,
                            "version": kept["version"] + 1}
                else:
                    held = "gone"
            if held or now - saved_at > SESSION_S:
                self.store.end_trip(trip_id, self.clock().isoformat())
                continue
            self.trips[trip_id] = {**{k: data[k] for k in ("owner", "seq", "position", "arrived")},
                                   "trip": Trip.restore(engine, kept), "status": "active", "heading_from": None,
                                   "off": 0, "change": data.get("change"), "logged": data.get("logged", 0),
                                   "seen": data.get("seen"), "lost_at": data.get("lost_at")}
            self._remember(self.trips[trip_id])

    # ---- people --------------------------------------------------------------

    def create_user(self, username, password, role):
        assert role in ROLES
        salt = secrets.token_bytes(16)
        self.store.save_user(username, role, salt, scrypt(password, salt))

    def login(self, username, password, address=None):
        now = self.clock().timestamp()
        with self.lock:
            self.wrong_from = {a: kept for a, times in self.wrong_from.items() if (kept := [t for t in times if now - t < LOGIN_WINDOW_S])}
            if address and len(self.wrong_from.get(address, ())) >= ADDRESS_TRIES:
                raise Refused(429, "too many failed tries from this device; wait a minute")
            self.failures = {name: times for name, times in self.failures.items() if now - times[-1] < LOGIN_WINDOW_S}
            recent = [t for t in self.failures.get(username, []) if now - t < LOGIN_WINDOW_S]
            if len(recent) >= LOGIN_TRIES:
                raise Refused(429, "too many failed tries; wait a minute")
            user = self.store.user(username)
            salt = user["salt"] if user else b"\0" * 16  # the same work whether or not the name exists
            digest = scrypt(password, salt)
            if not user or not hmac.compare_digest(digest, user["hash"]):
                self.failures[username] = [*recent, now]
                if address:
                    self.wrong_from.setdefault(address, []).append(now)
                raise Refused(401, "wrong name or password")
            return self.session(user["role"], username)

    def session(self, role, username):
        """A new sign-in for somebody whose password, or pass, has been checked."""
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.store.save_token(hashlib.sha256(token.encode()).hexdigest(), username, self.clock().timestamp() + SESSION_S)
        return {"token": token, "role": role, "username": username}

    def who(self, token):
        row = self.store.token(hashlib.sha256((token or "").encode()).hexdigest())
        if not row or row["expires"] < self.clock().timestamp():
            raise Refused(401, "please log in")
        return row["username"], self.store.user(row["username"])["role"]

    # ---- events and road status ----------------------------------------------

    def _apply(self, kind, payload):
        """Replay one stored event into System 5, or a gate mark into the engine."""
        if kind == "reroute":  # a record of why a route was changed; nothing to replay
            return None
        if kind == "gate_alert":
            alert = self.gate_alerts.setdefault(payload["gate_id"], {"at": payload["at"], "trips": set()})
            alert["trips"].add(payload["trip_id"])
            self.alerted.add((payload["gate_id"], payload["trip_id"]))
            return None
        if kind == "gate":
            self.gate_alerts.pop(payload["gate_id"], None)  # an operator has looked at it
            if payload["state"] == "open":  # if it is locked again later, losing the route is news again
                self.alerted = {key for key in self.alerted if key[0] != payload["gate_id"]}
            self.env.engine.marks[payload["gate_id"]] = payload["state"]
            self.gate_versions[payload["gate_id"]] = self.gate_versions.get(payload["gate_id"], 0) + 1
            return None
        if kind == "report":
            data = dict(payload)
            if data.get("ai_text"):
                self.ai_texts.setdefault(data["report_id"], data["ai_text"])
            for field in ("observed_at", "received_at"):
                data[field] = datetime.fromisoformat(data[field])
            return self.desk.submit(data)
        action, report_id, actor, role, why = (payload[k] for k in ("action", "report_id", "actor", "role", "why"))
        at = datetime.fromisoformat(payload["at"])
        if action == "close":
            self.desk.close(report_id, actor, role, at, why)
        elif action == "reopen":
            self.desk.reopen(report_id, actor, role, at, why)
        elif action == "partial":
            self.desk.verify(report_id, actor, role, at, why)
        self.decisions.append({**payload, "at": at})

    def _mine(self, incident):
        ids = {r.report_id for r in incident.reports}
        return [d for d in self.decisions if d["report_id"] in ids]

    def version_of(self, incident):
        return len(incident.reports) + len(self._mine(incident))

    def road_state(self, incident):
        """A closure stands until reopened. Otherwise the operator's latest word, else what System 5 says."""
        if incident.road_closed:
            return CLOSED
        said = [d for d in self._mine(incident) if d["action"] != "request_evidence"]
        if said:
            last = said[-1]  # in the order they were made
            if last["action"] == "partial":
                return PARTIAL
            if last["action"] == "uncertain":
                return CLEAR if incident.status == "expired" else WARNING
            if last["action"] == "open":
                newer = any(r.received_at > last["at"] and str(r.passability) in ("closed", "partial")
                            for r in incident.reports)
                return WARNING if newer else CLEAR
        return incident_state(incident)

    def _chosen(self, incident):
        """The close or partial decision whose chosen road still stands, or None."""
        for decision in reversed(self._mine(incident)):
            if decision["action"] in ("open", "reopen"):
                return None
            if decision["action"] in ("close", "partial"):
                return decision if decision.get("edges") else None
        return None

    def where(self, incident):
        """(first report, (segments, metres along each)): what an operator chose, else what the report is near."""
        first = next(r for r in incident.reports if r.report_id == incident.incident_id)
        chosen = self._chosen(incident)
        if chosen:
            net, ids = self.env.engine.router.net, set(chosen["edges"])
            edges = [i for i, e in enumerate(net.edges)
                     if f"{e.u}-{e.v}" in ids and (e.name or UNNAMED) == chosen["road"]]
            if edges:  # none only if the map has changed: then nothing that was blocked is silently dropped
                point = Point(self.env.xy(first.lat, first.lon))
                return first, (edges, [float(net.edges[i].line.project(point)) for i in edges])
        return first, self.env.segments(first.lat, first.lon, first.direction, first.road_id)

    def _options(self, incident):
        """{road: {direction: segments}} an operator can choose from: every road near the first report, each way it
        runs there, and both ways."""
        first = next(r for r in incident.reports if r.report_id == incident.incident_id)
        net = self.env.engine.router.net
        near = list(self.env.segments(first.lat, first.lon, "unknown", None)[0])
        if first.road_id:
            near += [i for i in self.env.segments(first.lat, first.lon, "unknown", first.road_id)[0] if i not in near]
        roads = {}
        for i in near:
            roads.setdefault(net.edges[i].name or UNNAMED, []).append(i)
        out = {}
        for road, edges in roads.items():
            ways = []  # [(bearing of the first segment, segments going that way)]
            for i in edges:
                bearing = net.edges[i].bearing(net.edges[i].length / 2)
                same = next((w for b, w in ways if turn(b, bearing) < 90), None)
                if same is None:
                    ways.append((bearing, [i]))
                else:
                    same.append(i)
            out[road] = {compass(b): w for b, w in ways}
            if len(ways) > 1:
                out[road]["both"] = edges
        return out

    def sync(self, force=False):
        """Work the incidents out again and replace the routing board with them."""
        with self.lock:
            now = self.clock()
            if not force and self.synced_at and (now - self.synced_at).total_seconds() < 1:
                return
            self.synced_at = now
            self._expire_lost(now)
            traffic = self._apply_traffic(now)
            self.incidents = self.desk.incidents(now)
            updates = {}
            for incident in self.incidents:
                state = self.road_state(incident)
                if state == CLEAR:
                    continue
                first, (edges, offsets) = self.where(incident)
                updates[incident.incident_id] = Update(incident.incident_id, self.version_of(incident), state,
                                                       tuple(edges), str(first.type), tuple(offsets))
            self.env.engine.board.latest = updates
            self.env.engine.delays = self._delays()
            road = ({edge: (state, offset) for edge, (state, offset, _) in self.env.engine.board.state().items()},
                    dict(self.env.engine.marks),
                    {name: (sorted(d["edges"]), d["sure"]) for name, d in self.env.engine.delays.items()}, traffic)
            changed = road != self.road
            if changed:
                self.road = road
                self.revision += 1
            stamp = now.timestamp()
            for trip_id, record in self.trips.items():
                if record["status"] == "active" and not record["arrived"] \
                        and (changed or stamp - record.get("checked_at", 0) >= self.env.engine.cfg["reroute"]["check_s"]):
                    record["checked_at"] = stamp
                    before = self._shown(record["trip"])
                    record["trip"].check(stamp)
                    if changed or before != self._shown(record["trip"]):
                        self._save(trip_id)
                        if not changed:
                            self.revision += 1

    @staticmethod
    def _shown(trip):
        return trip.version, trip.offered, trip.offer and trip.offer["id"], trip.decision and trip.decision["id"]

    def _apply_traffic(self, now):
        """Put the newest speeds on the router. Returns what differs from the base, to notice a change."""
        engine, traffic = self.env.engine, self.traffic
        base = self.env.refresh(now)
        if base is not None:
            traffic.base = list(base)
        traffic.set_recent(self.env.recent())
        engine.normal = traffic.base  # what a jam far ahead is weighed against
        live = bool(traffic.recent or traffic.simulated)
        if not live and not self.traffic_on:
            if base is None:
                traffic.base = engine.router.speeds
                return {}
        engine.router.speeds = traffic.speeds(now)
        engine.router.vmax = max(s.kmh for s in engine.router.speeds) / 3.6
        self.traffic_on = live
        changed = {i for i in (*traffic.recent, *traffic.simulated) if engine.router.speeds[i] != traffic.base[i]}
        engine.live, engine.slow = changed, traffic.slowed(changed, now)
        return {i: round(engine.router.speeds[i].kmh, 1) for i in changed}

    def _delays(self):
        """The assumed delays of reports that do not close the road. Where the speed is measured now, that
        speed says how slow it is and nothing is added."""
        engine, out = self.env.engine, {}
        seconds = engine.cfg["reroute"]["delay_s"]
        for incident in self.incidents:
            state = self.road_state(incident)
            if state not in (WARNING, PARTIAL):
                continue
            first, (edges, offsets) = self.where(incident)
            kind = str(first.type)
            if str(first.direction) == "unknown" and not self._chosen(incident):
                continue  # a report that says no direction only warns, until an operator chooses what it is about
            if kind not in seconds or set(edges) & engine.live or (state == PARTIAL and incident.status == "verified"
                                                                   and kind != "accident"):
                continue
            sure = state == PARTIAL or incident.status == "verified" or incident.sources >= 2
            out[incident.incident_id] = {"edges": dict(zip(edges, offsets)), "type": kind, "sure": sure,
                                         "seconds": seconds[kind], "weak": incident.status != "verified"}
        return out

    def demo_traffic(self, user, trip_id, level, road=None, road_id=None):
        """SIMULATED traffic for the demo: on a road ahead on this trip by name, or one road segment."""
        with self.lock:
            record = self._record(user, trip_id)
            if record["status"] != "active":
                raise Refused(409, "the trip has ended")
            net = self.env.engine.router.net
            if level == "clear" and not road and not road_id:
                self.traffic.simulated.clear()
            else:
                if road_id:
                    edges = [i for i, e in enumerate(net.edges) if f"{e.u}-{e.v}" == road_id]
                else:
                    edges = [i for i in record["trip"].ahead()[0] if net.edges[i].name == road]
                if not edges:
                    raise Refused(422, "no such road ahead on this trip")
                self.traffic.simulate(edges, level)
            self.sync(force=True)
            self._save(trip_id)
            return self.state(user, trip_id)

    def keep_old(self, user, trip_id):
        with self.lock:
            record = self._record(user, trip_id)
            if record["status"] != "active":
                raise Refused(409, "the trip has ended")
            self.sync(force=True)
            if not record["trip"].keep_old(self.clock().timestamp()):
                raise Refused(409, "the old route can no longer be taken")
            record["change"] = None
            self.revision += 1
            self._save(trip_id)
            return self.state(user, trip_id)

    def _expire_lost(self, now):
        """GPS lost for too long: routes planned from the last known position are withdrawn."""
        limit = self.env.engine.cfg["gps"]["keep_route_s"]
        for trip_id, record in self.trips.items():
            trip = record.get("trip")
            if record["status"] == "active" and not trip.gps_ok and not trip.expired \
                    and record.get("lost_at") is not None and now.timestamp() - record["lost_at"] >= limit:
                trip.expire_gps()
                self.revision += 1
                self._save(trip_id)

    # ---- reports and decisions ------------------------------------------------

    def report(self, user, role, body):
        if role not in SOURCE:
            raise Refused(403, "this user does not report road problems")
        now = self.clock()
        with self.lock:
            times = [t for t in self.report_times.get(user, []) if (now - t).total_seconds() < 60]
            if len(times) >= REPORTS_PER_MINUTE:
                raise Refused(429, "too many reports; wait a minute")
            self.report_times[user] = [*times, now]
            if role == "driver" and not body.get("stopped_or_passenger"):
                raise Refused(422, "report only when the vehicle is stopped, or as a passenger")
            if body.get("road_id"):
                net = self.env.engine.router.net
                point = self.env.xy(body["lat"], body["lon"])
                named = [e for e in net.edges if f"{e.u}-{e.v}" == body["road_id"]]
                if not named or min(e.line.distance(Point(point)) for e in named) > NAMED_ROAD_M:
                    raise Refused(422, "the named road is not where the report is")
            name = f"{user}:{body.get('report_id') or secrets.token_hex(8)}"
            data = {k: body[k] for k in ("lat", "lon", "type", "passability", "direction", "road_id", "note")
                    if body.get(k) is not None}
            data.update(report_id=name, source_type=SOURCE[role], source_id=user,
                        received_at=now.isoformat(), observed_at=body.get("observed_at") or now.isoformat())
            if body.get("ai_text"):  # a label for the operator; it changes nothing about the report itself
                data["ai_text"] = body["ai_text"][:MAX_TEXT]
            if body.get("corrects"):
                data["corrects"] = f"{user}:{body['corrects']}"
            return self._take(name, data)

    def roads_at(self, lat, lon, direction):
        """The names of the roads a report put at this point would be about."""
        net = self.env.engine.router.net
        edges = self.env.segments(lat, lon, direction, None)[0]
        return {"roads": list(dict.fromkeys(net.edges[i].name or UNNAMED for i in edges))}

    def reader_status(self):
        """Asked when a report form is opened, so this is when the model is first needed."""
        state = self.reader.wake() if hasattr(self.reader, "wake") else self.reader.state
        return {"state": "off" if state == "low_memory" else state}

    def read_report(self, user, role, text, lat, lon):
        """Fill a report form from typed text. Nothing is stored or sent: that takes `report`."""
        text = (text or "").strip()
        if not text or len(text) > MAX_TEXT:
            raise Refused(422, f"write between 1 and {MAX_TEXT} characters")
        now = self.clock()
        with self.lock:
            times = [t for t in self.read_times.get(user, []) if (now - t).total_seconds() < 60]
            if len(times) >= READS_PER_MINUTE:
                raise Refused(429, "too many texts; wait a minute or fill the form yourself")
            self.read_times[user] = [*times, now]
        if self.reader.state != "ready":
            raise Refused(503, NO_HELPER)
        try:  # outside the lock: a slow model must not hold up trips and closures
            if self.gazetteer is None:
                self.gazetteer = Gazetteer(self.env)
            return read(self.reader, self.gazetteer, text, self.env.xy(lat, lon))
        except Exception as error:  # whatever the model does wrong, the form still works
            print(f"AI report reader: {type(error).__name__}", flush=True)
            raise Refused(503, "the AI helper could not read this; fill the form yourself") from None

    def _take(self, name, data):
        status, why = self._apply("report", data)
        if status == "rejected":
            raise Refused(422, why)
        if status == "accepted":
            self.store.add_event("report", data)
            self.revision += 1
        self.sync(force=True)
        incident = next((i for i in self.incidents if any(r.report_id == name for r in i.reports)), None)
        return {"status": status, "report_id": name.split(":", 1)[-1],
                "incident_id": incident.incident_id if incident else None}

    def camera(self, site, result):
        """A System 2 result for one camera direction. A camera only reports: it never closes a road."""
        with self.lock:
            now = self.clock()
            reporter = self.cameras.setdefault(site["camera_id"], CameraReporter(
                self.desk.config, site["camera_id"], site["lat"], site["lon"], site.get("road_id"),
                site.get("direction", "unknown")))
            for data in reporter.reports(result, now):
                data = {**data, "observed_at": now.isoformat(), "received_at": now.isoformat()}
                self._take(data["report_id"], data)

    def find(self, incident_id):
        self.sync()
        for incident in self.incidents:
            if incident.incident_id == incident_id or any(r.report_id == incident_id for r in incident.reports):
                return incident
        raise Refused(404, "no such incident")

    def _way(self, key, edges):
        """One thing that can be chosen: its segments, its two ends and which way it goes."""
        net = self.env.engine.router.net
        section = self._section(edges)
        towards, mark = None, self.env.landmark()
        if mark and key != "both":
            middle = net.edges[edges[0]].line.interpolate(net.edges[edges[0]].length / 2)
            east, north = mark[1][0] - middle.x, mark[1][1] - middle.y
            if math.hypot(east, north) > TOWARDS_MIN_M \
                    and turn(math.degrees(math.atan2(east, north)) % 360, net.edges[edges[0]].bearing(
                        net.edges[edges[0]].length / 2)) <= TOWARDS_DEG:
                towards = mark[0]
        return {**section, "key": key, "towards": towards, "ids": [f"{net.edges[i].u}-{net.edges[i].v}" for i in edges],
                "segments": self._segments(edges)}

    def _segments(self, edges):
        net = self.env.engine.router.net
        return [{"road": net.edges[i].name or UNNAMED, "level": net.edges[i].level,
                 "heading": compass(net.edges[i].bearing(net.edges[i].length / 2)), "coords": self.coords([i])}
                for i in edges]

    def show(self, incident, full=False):
        now = self.clock()
        net = self.env.engine.router.net
        first, (edges, _) = self.where(incident)
        chosen = self._chosen(incident)
        out = {"id": incident.incident_id, "version": self.version_of(incident), "status": incident.status,
               "road_state": self.road_state(incident), "type": str(first.type), "priority": incident.priority,
               "priority_reasons": incident.reasons, "sources": incident.sources,
               "direction": str(first.direction), "lat": first.lat, "lon": first.lon,
               # every road the map shows for it, by name; once an operator chose one, that one alone
               "road": ", ".join(dict.fromkeys(net.edges[i].name or UNNAMED for i in edges)) or UNNAMED,
               "chosen": {"road": chosen["road"], "direction": chosen["direction"]} if chosen else None,
               "conflict": incident.status == "needs_review",
               "age_s": round((now - max(r.observed_at for r in incident.reports)).total_seconds()),
               "evidence_requested": any(d["action"] == "request_evidence" for d in self._mine(incident)),
               "decision": next((d["action"] for d in reversed(self._mine(incident))
                                 if d["action"] != "request_evidence"), None),
               "possible_matches": incident.possible_matches,
               "ai_filled": any(r.report_id in self.ai_texts for r in incident.reports)}
        if full:
            out["segments"] = self._segments(edges)
            out["choices"] = [{"road": road, "directions": [self._way(key, w) for key, w in ways.items()]}
                              for road, ways in self._options(incident).items()]
            out["reports"] = [{"report_id": r.report_id, "source_type": str(r.source_type), "source_id": r.source_id,
                               "observed_at": r.observed_at.isoformat(), "passability": str(r.passability),
                               "direction": str(r.direction), "note": r.note,
                               "age_s": round((now - r.observed_at).total_seconds()),
                               "ai_text": self.ai_texts.get(r.report_id), "corrects": r.corrects} for r in incident.reports]
            out["audit"] = self.store.audit([r.report_id for r in incident.reports])
            out["section"] = self._section(edges)
        return out

    def _junction(self, node, road):
        """What a person would call the end of a section: a crossing road, else a mapped place nearby, else
        nothing. No name is made up."""
        net = self.env.engine.router.net
        names = sorted({net.edges[i].name for i in (*net.out.get(node, ()), *net.into.get(node, ()))
                        if net.edges[i].name and net.edges[i].name != road})
        if names:
            return names[0]
        at = self.env.engine.router.node_xy[node]
        near = min(((math.dist(at, xy), name) for name, xy in self.env.places()), default=None)
        return near[1] if near and near[0] <= LANDMARK_M else None

    def _section(self, edges):
        """The stretch a decision would act on: its ends, length, direction arrows and the trips on it."""
        if not edges:
            return None
        net = self.env.engine.router.net
        both = any(net.reverse_of(i, j) for i in edges for j in edges)
        one_way = []
        for i in edges:
            if not any(net.reverse_of(i, j) for j in one_way):
                one_way.append(i)
        first = next((i for i in one_way if all(net.edges[j].v != net.edges[i].u for j in one_way)), one_way[0])
        last = next((i for i in one_way if all(net.edges[j].u != net.edges[i].v for j in one_way)), one_way[-1])
        road = next((net.edges[i].name for i in one_way if net.edges[i].name), "")
        arrows = []
        for i in edges:
            edge = net.edges[i]
            middle = edge.line.interpolate(edge.length / 2)
            lat, lon = self.env.latlon(middle.x, middle.y)
            arrows.append({"at": [round(float(lat), 6), round(float(lon), 6)],
                           "bearing": round(edge.bearing(edge.length / 2))})
        on = sum(1 for r in self.trips.values()
                 if r["status"] == "active" and set(edges) & set(r["trip"].ahead()[0]))
        return {"from": self._junction(net.edges[first].u, road), "to": self._junction(net.edges[last].v, road),
                "length_m": round(sum(net.edges[i].length for i in one_way)), "two_way": both, "arrows": arrows,
                "trips": on}

    def list_incidents(self, full=False):
        with self.lock:
            self.sync()
            return [self.show(i, full) for i in self.incidents]

    def decide(self, user, role, incident_id, action, reason, expected_version, road=None, direction=None):
        if role not in DECIDERS:
            raise Refused(403, "only an operator or authority can decide")
        action = "close" if action == "closed" else action
        with self.lock:
            self.sync(force=True)
            incident = self.find(incident_id)
            latest = self.version_of(incident)
            if expected_version != latest:
                raise Refused(409, {"message": "this incident changed; look again before deciding",
                                    "latest_version": latest, "incident": self.show(incident, full=True)})
            if not reason.strip():
                raise Refused(422, "a reason is needed")
            if incident.road_closed and action in ("open", "partial", "uncertain"):
                raise Refused(422, "the road is closed: only reopening lifts a closure")
            if action == "reopen" and not incident.road_closed:
                raise Refused(422, "the road is not closed")
            first, (edges, _) = self.where(incident)
            if action in ("close", "partial") and not edges:
                raise Refused(422, "no road segment within reach of this report, so nothing would be blocked; "
                                   "ask for a report with the road named")
            chosen = {}
            if action in ("close", "partial"):  # only what was chosen, never every road near the report
                picked = self._options(incident).get(road, {}).get(direction)
                if not picked:
                    raise Refused(422, "choose the road and the direction, or both directions")
                net = self.env.engine.router.net
                chosen = {"road": road, "direction": direction,
                          "edges": [f"{net.edges[i].u}-{net.edges[i].v}" for i in picked]}
            now = self.clock()
            payload = {"action": action, "report_id": incident.incident_id, "actor": user, "role": role,
                       "why": reason.strip(), "at": now.isoformat(), **chosen}
            self.store.add_event("decision", payload)
            self.store.add_audit(now.isoformat(), user, role, action, incident.incident_id, reason.strip())
            self._apply("decision", payload)
            self.revision += 1
            self.sync(force=True)
            return self.show(self.find(payload["report_id"]), full=True)

    # ---- gates ----------------------------------------------------------------

    def _gate(self, g):
        lat, lon = self.env.latlon(*g.xy)
        return {"id": g.gate_id, "label": g.label or f"Gate on {g.road or 'an unnamed road'}",
                "road": g.road or "unnamed road", "lat": round(float(lat), 6),
                "lon": round(float(lon), 6), "restricted": g.restricted, "tagged_locked": g.locked_tag}

    def show_gate(self, gate_id):
        g = self.env.engine.gates.get(gate_id)
        if not g:
            raise Refused(404, "no such gate")
        ahead = any(r["status"] == "active" and gate_id in r["trip"].gates_to_pass() for r in self.trips.values())
        return {**self._gate(g), "mark": self.env.engine.marks.get(gate_id),
                "version": self.gate_versions.get(gate_id, 0), "on_route": ahead,
                "alert": ({"at": alert["at"], "trips": len(alert["trips"])}
                          if (alert := self.gate_alerts.get(gate_id)) else None),
                "audit": self.store.audit([f"gate:{gate_id}"])}

    def list_gates(self, query=""):
        """Gates with an alert, marked or ahead of a trip; with a query, gates whose label has those words."""
        with self.lock:
            self.sync()
            engine = self.env.engine
            if query.strip():
                words = query.strip().lower()
                ids = set([i for i, g in engine.gates.items() if words in f"{g.label} {g.road}".lower()][:50])
            else:
                ids = set(engine.marks) & set(engine.gates)
                for r in self.trips.values():
                    if r["status"] == "active":
                        ids |= set(r["trip"].gates_to_pass())
            ids |= set(self.gate_alerts) & set(engine.gates)  # an unanswered alert is always listed
            return sorted((self.show_gate(i) for i in ids),
                          key=lambda g: (not g["alert"], not g["on_route"], g["label"], g["id"]))

    def mark_gate(self, user, role, gate_id, state, reason, expected_version):
        if role not in DECIDERS:
            raise Refused(403, "only an operator or authority can mark a gate")
        with self.lock:
            shown = self.show_gate(gate_id)
            if expected_version != shown["version"]:
                raise Refused(409, {"message": "this gate changed; look again before deciding",
                                    "latest_version": shown["version"], "gate": shown})
            if not reason.strip():
                raise Refused(422, "a reason is needed")
            now = self.clock().isoformat()
            payload = {"gate_id": gate_id, "state": state, "actor": user, "role": role, "why": reason.strip(),
                       "at": now}
            self.store.add_event("gate", payload)
            self.store.add_audit(now, user, role, f"gate {state}", f"gate:{gate_id}", reason.strip())
            self._apply("gate", payload)
            self.revision += 1
            self.sync(force=True)
            return self.show_gate(gate_id)

    # ---- trips ----------------------------------------------------------------

    def coords(self, path):
        out = []
        for i in path:
            for x, y in self.env.engine.router.net.edges[i].line.coords:
                point = [round(v, 6) for v in self.env.latlon(x, y)]
                if not out or out[-1] != point:
                    out.append(point)
        return out

    def start_trip(self, user, role, origin, destination):
        if role != "driver":
            raise Refused(403, "only a driver starts a trip")
        with self.lock:
            now = self.clock()
            times = [t for t in self.trip_times.get(user, []) if (now - t).total_seconds() < 60]
            if len(times) >= TRIPS_PER_MINUTE:
                raise Refused(429, "too many trips started; wait a minute")
            self.trip_times[user] = [*times, now]
            self.traffic.simulated.clear()  # a new demonstration starts without the last one's SIMULATED traffic
            self.sync(force=True)
            trip = Trip(self.env.engine, self.env.xy(*origin), self.env.xy(*destination))
            if trip.message == NOT_SUPPORTED:
                raise Refused(422, NOT_SUPPORTED)
            for old, record in list(self.trips.items()):  # one active trip per driver; nothing is left tracking
                if record["owner"] == user and record["status"] == "active":
                    self.end_trip(user, old)
            trip_id = secrets.token_urlsafe(9)
            self.trips[trip_id] = {"owner": user, "trip": trip, "status": "active", "position": None, "seq": -1,
                                   "heading_from": None, "off": 0, "arrived": trip.message == "already there"}
            self.store.add_trip(trip_id, user, self.clock().isoformat())
            self._save(trip_id)
            self.revision += 1
            return self.state(user, trip_id)

    def _record(self, user, trip_id):
        record = self.trips.get(trip_id)
        if not record or record["owner"] != user:
            raise Refused(404, "no such trip")
        return record

    def end_trip(self, user, trip_id):
        with self.lock:
            record = self._record(user, trip_id)
            record.update(status="ended", position=None, heading_from=None, trip=None)
            self.store.end_trip(trip_id, self.clock().isoformat())
            self.revision += 1
            return self.state(user, trip_id)

    def stamp(self, trip_id):
        """Changes when this trip's state may have: it moved, or something shared changed."""
        return self.revision - self.moves, self.trips.get(trip_id, {}).get("moves", 0)

    def location(self, user, trip_id, lat, lon, gps_lost, seq, heading=None):
        with self.lock:
            record = self._record(user, trip_id)
            if record["status"] != "active":
                raise Refused(409, "the trip has ended; no more locations are accepted")
            if seq <= record["seq"]:
                return self.state(user, trip_id)  # an older position arriving late
            record["seq"] = seq
            self.sync()
            trip = record["trip"]
            if gps_lost:
                if trip.gps_ok:
                    record["lost_at"] = self.clock().timestamp()
                trip.lose_gps(keep=True)
                record.pop("recent", None)
            elif lat is None or lon is None:
                raise Refused(422, "a location needs lat and lon")
            else:
                self.store.add_track(trip_id, self.clock().isoformat(), lat, lon)
                was_lost = not trip.gps_ok
                trip.gps_ok, record["lost_at"] = True, None
                known = self._place(record, self.env.xy(lat, lon))
                record["position"] = {"lat": lat, "lon": lon, "heading": heading}
                record["seen"] = self.clock().timestamp()
                if not known:
                    pass  # which road and direction is not clear yet: plan nothing from an old position
                elif was_lost or trip.route is None:
                    trip.regain_gps()
            self.revision += 1
            self.moves += 1
            record["moves"] = record.get("moves", 0) + 1
            self._save(trip_id)
            return self.state(user, trip_id)

    def _place(self, record, xy):
        """Where the vehicle is now. Puts it on the route ahead, or else on the road it is clearly on.
        Returns False if neither can be told."""
        trip, net = record["trip"], self.env.engine.router.net
        previous, record["heading_from"] = record["heading_from"], xy
        point = Point(xy)
        if trip.route:
            best, travelled = None, -trip.offset
            for index in range(trip.at, len(trip.route.path)):
                line = net.edges[trip.route.path[index]].line
                distance = line.distance(point)
                if distance <= ON_ROUTE_M and (best is None or distance < best[0] - 1):
                    best = (distance, index, line.project(point))
                travelled += line.length
                if travelled > LOOK_AHEAD_M:
                    break
            if best:
                record["off"], before = 0, trip.at
                trip.locate(best[1], best[2])
                heading = self._against(record, xy, before, best[2])
                if heading is not None:  # still on the route's line, but going the other way along it
                    if not self._face(record, xy, heading, strict=True):
                        trip.hold(WRONG_WAY)
                    record.update(arrived=False, recent=[])
                    return True
                last = best[1] == len(trip.route.path) - 1
                record["arrived"] = last and best[2] >= net.edges[trip.route.path[-1]].length - ARRIVE_M
                return True
            record["off"] += 1
            if record["off"] < 2:
                return True  # one stray fix changes nothing
        elif not trip.held and trip.driven and net.edges[trip.driven[-1]].line.distance(point) <= ON_ROUTE_M:
            trip.offset = max(trip.offset, net.edges[trip.driven[-1]].line.project(point))
            return True
        if previous is None or math.dist(previous, xy) < 5:
            return False
        heading = math.degrees(math.atan2(xy[0] - previous[0], xy[1] - previous[1])) % 360
        return self._face(record, xy, heading, strict=trip.held)

    def _face(self, record, xy, heading, strict):
        """Put the vehicle on the nearest road that runs the way it is going and plan from there. strict: that
        road must be about as close as any road, so a one-way road driven backwards is not mistaken for another."""
        trip, net = record["trip"], self.env.engine.router.net
        choices, nearest = [], math.inf
        for i, offset, distance, _ in net.candidates(xy[0], xy[1], ON_ROUTE_M):
            nearest = min(nearest, distance)
            angle = abs(net.edges[i].bearing(offset) - heading) % 360
            if min(angle, 360 - angle) <= 45 and i not in self.env.engine.router.unusable:
                choices.append((distance, i, offset))
        if not choices or (strict and min(choices)[0] > nearest + SAME_ROAD_M):
            return False
        _, edge, offset = min(choices)
        record["off"] = 0
        if trip.route or trip.held:
            trip.place(edge, offset)
        else:
            trip.driven, trip.offset = [edge], offset
        return True

    def _against(self, record, xy, before, along):
        """The heading of travel if several positions say the vehicle is going against its route, else None.
        Each position in the later half of a stretch is compared with one in the earlier half, so GPS noise
        that moves one or two of them does not count."""
        trip, net, rules = record["trip"], self.env.engine.router.net, self.env.engine.cfg["wrong_way"]
        path, at = trip.route.path, trip.at
        turned = any(turn(net.edges[b].bearing(0), net.edges[a].bearing(net.edges[a].length)) > 90
                     for a, b in zip(path[before:at], path[before + 1:at + 1]))
        if record.get("version") != trip.version or turned:  # earlier positions were judged against another way
            record.update(version=trip.version, recent=[])
        recent = record.setdefault("recent", [])
        if not recent or math.dist(recent[-1], xy) >= 1:
            recent.append(xy)
        del recent[:-rules["max_fixes"]]
        bearing = net.edges[path[at]].bearing(along)  # the road's direction where the vehicle is now
        ahead = (math.sin(math.radians(bearing)), math.cos(math.radians(bearing)))
        for n in range(rules["min_fixes"], len(recent) + 1, 2):
            half = n // 2
            moves = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(recent[-n:-half], recent[-half:])]
            east, north = sum(m[0] for m in moves) / half, sum(m[1] for m in moves) / half
            moved = math.hypot(east, north)
            if moved >= rules["moved_m"] and all(m[0] * ahead[0] + m[1] * ahead[1] < 0 for m in moves) \
                    and (east * ahead[0] + north * ahead[1]) / moved <= math.cos(math.radians(rules["angle_deg"])):
                return math.degrees(math.atan2(east, north)) % 360
        return None

    def detour(self, user, trip_id, offer_id, accept):
        with self.lock:
            record = self._record(user, trip_id)
            if record["status"] != "active":
                raise Refused(409, "the trip has ended")
            self.sync(force=True)
            record["trip"].now = self.clock().timestamp()
            done = record["trip"].accept(offer_id) if accept else record["trip"].reject(offer_id)
            if not done:
                raise Refused(409, "that offer is no longer open")
            self.revision += 1
            self._save(trip_id)
            return self.state(user, trip_id)

    def state(self, user, trip_id):
        """The latest picture of a trip. Alert ids are stable, so a reconnecting client does not repeat them."""
        with self.lock:
            record = self._record(user, trip_id)
            self.sync()
            out = {"id": trip_id, "status": record["status"], "position": record["position"], "route": None,
                   "message": "trip ended", "gps_ok": True, "arrived": record["arrived"], "offer": None,
                   "alerts": [], "next_turn": None, "label": ETA_LABEL, "revision": self.revision, "closed": [],
                   "gates": []}
            if record["status"] != "active":
                return out
            trip, engine = record["trip"], self.env.engine
            out["closed"] = [self.coords([i]) for i, s in sorted(engine.board.state().items()) if s[0] == CLOSED]
            out.update(message=trip.message, gps_ok=trip.gps_ok, from_last_known=trip.from_last_known,
                       position_age_s=self._age(record))
            if trip.route:
                path, offset = trip.ahead()
                # weighed the same way as the decisions, so that the times on the screen agree
                with engine.believing(trip.believed), trip._looking():
                    eta, low, high, used = engine.time_of(path, offset, engine.board.state())
                turns = [{"in_m": d, "action": a, "road": road} for d, a, road in engine.turn_list(path, offset)
                         if d >= 0]
                metres = sum(engine.router.net.edges[i].length for i in path) - offset
                out["route"] = {"version": trip.version, "coords": self.coords(trip.route.path), "metres": round(metres),
                                "eta_s": round(eta), "eta_low_s": round(low), "eta_high_s": round(high),
                                "shares": {k: v / sum(used.values()) for k, v in sorted(used.items())} if sum(used.values()) else {},
                                "turns": turns, "label": ETA_LABEL,
                                # when the oldest and newest bus speed used on this route were measured; None if none
                                "bus_data_at": self._bus_data_at(path),
                                # bus speeds, recent or usual, cover less than half of what is left
                                "limited_data": used.get("a recent bus", 0) + used.get("b usual bus", 0)
                                < 0.5 * sum(used.values())}
                out["next_turn"] = turns[0] if turns else None
                decision = trip.decision if trip.decision and trip.decision["version"] == trip.version else None
                if trip.version > 1:
                    why = record.get("change")
                    switch = trip.switch if trip.switch and trip.switch["version"] == trip.version else None
                    if switch:
                        why = {**{k: switch[k] for k in ("cause", "road", "old_s", "new_s", "version")},
                               "delta_s": switch["new_s"] - switch["old_s"],
                               "keep_old": switch["kind"] == "switched" and trip.can_keep_old()}
                        if switch["kind"] == "kept":
                            why["kept"] = True
                    out["alerts"].append({**(why if why and why["version"] == trip.version else {}),
                                          **({"last_known": True} if trip.from_last_known else {}),
                                          "id": f"route-{trip.version}", "kind": "route_changed",
                                          "version": trip.version})
                out["gates"] = [self._gate(engine.gates[g]) for g in trip.gates_to_pass()]
                if out["gates"]:
                    out["alerts"].append({"id": f"gate-{trip.version}", "kind": "gate"})
                out["alerts"] += self._warnings(path, offset)
                if decision and decision["kind"] == "fastest" and trip._slow_ahead(path, offset) and not trip.offer:
                    out["alerts"].append({"id": f"fastest-{decision['road']}-{decision['cause']}", "kind": "fastest",
                                          **{k: decision[k] for k in ("cause", "road", "old_s", "new_s")}})
                if trip.offer:
                    plan = trip.offer["plan"]
                    out["offer"] = {"id": trip.offer["id"], "saving_s": round(trip.offer["saving_s"]),
                                    **{k: trip.offer[k] for k in ("cause", "old_s", "new_s") if k in trip.offer},
                                    "eta_s": round(plan.eta_s), "coords": self.coords(plan.path),
                                    "gates": [self._gate(engine.gates[g]) for g in plan.gates]}
                    out["alerts"].append({"id": f"offer-{trip.offer['id']}", "kind": "offer"})
            elif not record["arrived"]:
                lost = {} if trip.gps_ok else {"withdrawn": True}  # a route was taken away while the position is unknown
                if trip.held and trip.message == WRONG_WAY:
                    lost = {"wrong_way": True}
                elif trip.locked_by and trip.gps_ok:
                    lost = {"locked_gate": True}
                    out["gates"] = [self._gate(engine.gates[g]) for g in trip.locked_by if g in engine.gates]
                out["alerts"].append({"id": f"noroute-{trip.version}", "kind": "no_route", **lost})
            return out

    def _warnings(self, path, offset):
        out = []
        net = self.env.engine.router.net
        for update in self.env.engine.board.latest.values():
            if update.state not in (WARNING, PARTIAL):
                continue
            for n, edge in enumerate(update.edges):
                passed = update.offsets and path and edge == path[0] and update.offsets[n] <= offset
                if edge in path and not passed:
                    delay = self.env.engine.delays.get(update.source_id)
                    out.append({"id": f"warn-{update.source_id}-{update.state}",
                                "kind": "partial" if update.state == PARTIAL else "warning",
                                "confirmed": bool(delay and delay["sure"]),
                                "assumed_delay_s": delay["seconds"] if delay else None,
                                "road": net.edges[edge].name, "type": update.why})
                    break
        return sorted(out, key=lambda a: a["id"])

    def _bus_data_at(self, path):
        now, speeds = self.clock().timestamp(), self.env.engine.router.speeds
        ages = [speeds[i].age_s for i in path if speeds[i].source == "a recent bus"]
        return [round(now - max(ages)), round(now - min(ages))] if ages else None

    def _age(self, record):
        """Whole seconds since the position was received, or None if there has been none."""
        seen = record.get("seen")
        return None if seen is None else max(0, int(self.clock().timestamp() - seen))

    def ambulances(self, role):
        """Active trips, for the operator's map."""
        if role not in DECIDERS:
            raise Refused(403, "only an operator or authority can see ambulances")
        with self.lock:
            self.sync()
            out = []
            for trip_id, record in self.trips.items():
                if record["status"] != "active":
                    continue
                path = record["trip"].route.path if record["trip"].route else []
                out.append({"id": trip_id, "driver": record["owner"], "position": record["position"],
                            "coords": self.coords(path), "routed": bool(path),
                            "age_s": self._age(record), "gps_ok": record["trip"].gps_ok})
            return {"trips": out}

    def hospitals(self, at=None):
        """Without a position, the list as it is. With one (lat, lon): nearest first, with the road distance and
        time for the closest few, which is all that can be worked out quickly."""
        listed = self.env.hospitals()
        if at is None:
            return {"hospitals": listed, "note": HOSPITAL_NOTE}
        here, engine = self.env.xy(*at), self.env.engine
        out = [{**h, "kind": "check" if h.get("check") else "clinic" if CLINIC.search(h["name"]) else "hospital",
                "straight_m": round(math.dist(here, self.env.xy(h["lat"], h["lon"])))} for h in listed]
        out.sort(key=lambda h: (h["straight_m"], h["name"]))
        origin = engine.snap(here)
        for kind in ("hospital", "clinic"):
            for h in [h for h in out if h["kind"] == kind][:NEAREST]:
                goal = engine.snap(self.env.xy(h["lat"], h["lon"]))
                if origin is None or goal is None:
                    continue
                with self.lock:
                    plan = engine.route(goal, origin=origin, alternatives=False)
                if plan.ok and plan.path:
                    h.update(metres=round(plan.metres), eta_s=round(plan.eta_s))
        out.sort(key=lambda h: (h.get("metres", math.inf), h["straight_m"], h["name"]))
        return {"hospitals": out, "note": HOSPITAL_NOTE}


def compass(bearing):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((bearing + 22.5) // 45) % 8]
