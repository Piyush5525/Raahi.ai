"""Every rule of the backend: who may do what, incidents, road status, trips. The web layer only calls this.

Incidents come from System 5 (worked out again from stored events), road status goes to the routing board,
camera results come from System 2. ETAs are estimates, not validated for ambulances.
"""
import hashlib
import hmac
import math
import secrets
import threading
from datetime import datetime, timedelta, timezone

from shapely.geometry import Point

from incidents import Desk
from reports_camera import CameraReporter
from route_engine import CLEAR, CLOSED, ETA_LABEL, NOT_SUPPORTED, PARTIAL, WARNING, Trip, Update
from route_map import HOSPITAL_NOTE, incident_state, segments_near

ROLES = ("driver", "operator", "authority")
DECIDERS = ("operator", "authority")
ACTIONS = ("request_evidence", "open", "partial", "closed", "close", "uncertain", "reopen")
SESSION_S = 12 * 3600
LOGIN_TRIES, LOGIN_WINDOW_S = 5, 60
REPORTS_PER_MINUTE = 10
TRIPS_PER_MINUTE = 30
ON_ROUTE_M, LOOK_AHEAD_M, ARRIVE_M = 40, 800, 30
NAMED_ROAD_M = 100  # a report may name a road only if it is this close to it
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
        """Bring speeds up to date, if this map has live ones."""


def utcnow():
    return datetime.now(timezone.utc)


def scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)


class Service:
    def __init__(self, env, store, clock=utcnow):
        self.env, self.store, self.clock = env, store, clock
        self.lock = threading.RLock()
        self.desk = Desk()
        self.decisions = []  # operator decisions: action, report_id, at, actor
        self.trips = {}
        self.failures, self.report_times, self.trip_times = {}, {}, {}
        self.revision, self.synced_at, self.road = 0, None, {}
        self.moves = 0  # revisions that changed one trip's position and nothing else
        self.incidents = []
        self.cameras = {}
        store.drop_all_tracks()
        for kind, payload in store.events():
            self._apply(kind, payload)

    # ---- people --------------------------------------------------------------

    def create_user(self, username, password, role):
        assert role in ROLES
        salt = secrets.token_bytes(16)
        self.store.save_user(username, role, salt, scrypt(password, salt))

    def login(self, username, password):
        now = self.clock().timestamp()
        with self.lock:
            self.failures = {name: times for name, times in self.failures.items() if now - times[-1] < LOGIN_WINDOW_S}
            recent = [t for t in self.failures.get(username, []) if now - t < LOGIN_WINDOW_S]
            if len(recent) >= LOGIN_TRIES:
                raise Refused(429, "too many failed tries; wait a minute")
            user = self.store.user(username)
            salt = user["salt"] if user else b"\0" * 16  # the same work whether or not the name exists
            digest = scrypt(password, salt)
            if not user or not hmac.compare_digest(digest, user["hash"]):
                self.failures[username] = [*recent, now]
                raise Refused(401, "wrong name or password")
            token = secrets.token_urlsafe(32)
            self.store.save_token(hashlib.sha256(token.encode()).hexdigest(), username, now + SESSION_S)
            return {"token": token, "role": user["role"], "username": username}

    def who(self, token):
        row = self.store.token(hashlib.sha256((token or "").encode()).hexdigest())
        if not row or row["expires"] < self.clock().timestamp():
            raise Refused(401, "please log in")
        return row["username"], self.store.user(row["username"])["role"]

    # ---- events and road status ----------------------------------------------

    def _apply(self, kind, payload):
        """Replay one stored event into System 5."""
        if kind == "report":
            data = dict(payload)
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

    def where(self, incident):
        first = next(r for r in incident.reports if r.report_id == incident.incident_id)
        return first, self.env.segments(first.lat, first.lon, first.direction, first.road_id)

    def sync(self, force=False):
        """Work the incidents out again and replace the routing board with them."""
        with self.lock:
            now = self.clock()
            if not force and self.synced_at and (now - self.synced_at).total_seconds() < 1:
                return
            self.synced_at = now
            self.env.refresh(now)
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
            road = {edge: (state, offset) for edge, (state, offset, _) in self.env.engine.board.state().items()}
            if road != self.road:
                self.road = road
                self.revision += 1
                for record in self.trips.values():
                    if record["status"] == "active":
                        record["trip"].check()

    # ---- reports and decisions ------------------------------------------------

    def report(self, user, role, body):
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
            if body.get("corrects"):
                data["corrects"] = f"{user}:{body['corrects']}"
            return self._take(name, data)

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

    def show(self, incident, full=False):
        now = self.clock()
        net = self.env.engine.router.net
        first, (edges, _) = self.where(incident)
        out = {"id": incident.incident_id, "version": self.version_of(incident), "status": incident.status,
               "road_state": self.road_state(incident), "type": str(first.type), "priority": incident.priority,
               "priority_reasons": incident.reasons, "sources": incident.sources,
               "direction": str(first.direction), "lat": first.lat, "lon": first.lon,
               "road": next((net.edges[i].name for i in edges if net.edges[i].name), "") or "unnamed road",
               "conflict": incident.status == "needs_review",
               "age_s": round((now - max(r.observed_at for r in incident.reports)).total_seconds()),
               "evidence_requested": any(d["action"] == "request_evidence" for d in self._mine(incident)),
               "decision": next((d["action"] for d in reversed(self._mine(incident))
                                 if d["action"] != "request_evidence"), None),
               "possible_matches": incident.possible_matches}
        if full:
            out["segments"] = [{"road": net.edges[i].name or "unnamed road", "level": net.edges[i].level,
                                "heading": compass(net.edges[i].bearing(net.edges[i].length / 2)),
                                "coords": self.coords([i])} for i in edges]
            out["reports"] = [{"report_id": r.report_id, "source_type": str(r.source_type), "source_id": r.source_id,
                               "observed_at": r.observed_at.isoformat(), "passability": str(r.passability),
                               "direction": str(r.direction), "note": r.note,
                               "age_s": round((now - r.observed_at).total_seconds()),
                               "corrects": r.corrects} for r in incident.reports]
            out["audit"] = self.store.audit([r.report_id for r in incident.reports])
        return out

    def list_incidents(self):
        with self.lock:
            self.sync()
            return [self.show(i) for i in self.incidents]

    def decide(self, user, role, incident_id, action, reason, expected_version):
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
            now = self.clock()
            payload = {"action": action, "report_id": incident.incident_id, "actor": user, "role": role,
                       "why": reason.strip(), "at": now.isoformat()}
            self.store.add_event("decision", payload)
            self.store.add_audit(now.isoformat(), user, role, action, incident.incident_id, reason.strip())
            self._apply("decision", payload)
            self.revision += 1
            self.sync(force=True)
            return self.show(self.find(payload["report_id"]), full=True)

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
            self.sync(force=True)
            trip = Trip(self.env.engine, self.env.xy(*origin), self.env.xy(*destination), auto_detour=False)
            if trip.message == NOT_SUPPORTED:
                raise Refused(422, NOT_SUPPORTED)
            for old, record in list(self.trips.items()):  # one active trip per driver; nothing is left tracking
                if record["owner"] == user and record["status"] == "active":
                    self.end_trip(user, old)
            trip_id = secrets.token_urlsafe(9)
            self.trips[trip_id] = {"owner": user, "trip": trip, "status": "active", "position": None, "seq": -1,
                                   "heading_from": None, "off": 0, "arrived": trip.message == "already there"}
            self.store.add_trip(trip_id, user, self.clock().isoformat())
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

    def location(self, user, trip_id, lat, lon, gps_lost, seq):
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
                trip.lose_gps()
            elif lat is None or lon is None:
                raise Refused(422, "a location needs lat and lon")
            else:
                self.store.add_track(trip_id, self.clock().isoformat(), lat, lon)
                was_lost = not trip.gps_ok
                trip.gps_ok = True
                known = self._place(record, self.env.xy(lat, lon))
                record["position"] = {"lat": lat, "lon": lon}
                if not known:
                    pass  # which road and direction is not clear yet: plan nothing from an old position
                elif was_lost or trip.route is None:
                    trip.regain_gps()
                elif trip.offered or trip.offer:
                    trip.check()
            self.revision += 1
            self.moves += 1
            record["moves"] = record.get("moves", 0) + 1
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
                record["off"] = 0
                trip.locate(best[1], best[2])
                last = best[1] == len(trip.route.path) - 1
                record["arrived"] = last and best[2] >= net.edges[trip.route.path[-1]].length - ARRIVE_M
                return True
            record["off"] += 1
            if record["off"] < 2:
                return True  # one stray fix changes nothing
        elif trip.driven and net.edges[trip.driven[-1]].line.distance(point) <= ON_ROUTE_M:
            trip.offset = max(trip.offset, net.edges[trip.driven[-1]].line.project(point))
            return True
        if previous is None or math.dist(previous, xy) < 5:
            return False
        heading = math.degrees(math.atan2(xy[0] - previous[0], xy[1] - previous[1])) % 360
        choices = []
        for i, offset, distance, _ in net.candidates(xy[0], xy[1], ON_ROUTE_M):
            angle = abs(net.edges[i].bearing(offset) - heading) % 360
            if min(angle, 360 - angle) <= 45 and i not in self.env.engine.router.unusable:
                choices.append((distance, i, offset))
        if not choices:
            return False
        _, edge, offset = min(choices)
        trip.driven, trip.offset, record["off"] = [edge], offset, 0
        if trip.route:
            trip._announce(trip._replan())
        return True

    def detour(self, user, trip_id, offer_id, accept):
        with self.lock:
            record = self._record(user, trip_id)
            if record["status"] != "active":
                raise Refused(409, "the trip has ended")
            self.sync(force=True)
            done = record["trip"].accept(offer_id) if accept else record["trip"].reject(offer_id)
            if not done:
                raise Refused(409, "that offer is no longer open")
            self.revision += 1
            return self.state(user, trip_id)

    def state(self, user, trip_id):
        """The latest picture of a trip. Alert ids are stable, so a reconnecting client does not repeat them."""
        with self.lock:
            record = self._record(user, trip_id)
            self.sync()
            out = {"id": trip_id, "status": record["status"], "position": record["position"], "route": None,
                   "message": "trip ended", "gps_ok": True, "arrived": record["arrived"], "offer": None,
                   "alerts": [], "next_turn": None, "label": ETA_LABEL, "revision": self.revision, "closed": []}
            if record["status"] != "active":
                return out
            trip, engine = record["trip"], self.env.engine
            out["closed"] = [self.coords([i]) for i, s in sorted(engine.board.state().items()) if s[0] == CLOSED]
            out.update(message=trip.message, gps_ok=trip.gps_ok)
            if trip.route:
                path, offset = trip.ahead()
                eta, low, high, _ = engine.time_of(path, offset, engine.board.state())
                turns = [{"in_m": d, "action": a, "road": road} for d, a, road in engine.turn_list(path, offset)
                         if d >= 0]
                metres = sum(engine.router.net.edges[i].length for i in path) - offset
                out["route"] = {"version": trip.version, "coords": self.coords(trip.route.path), "metres": round(metres),
                                "eta_s": round(eta), "eta_low_s": round(low), "eta_high_s": round(high),
                                "shares": trip.route.shares, "turns": turns, "label": ETA_LABEL}
                out["next_turn"] = turns[0] if turns else None
                if trip.version > 1:
                    out["alerts"].append({"id": f"route-{trip.version}", "kind": "route_changed",
                                          "version": trip.version})
                notes = [n for n in trip.route.warnings if "gate" in n]
                out["alerts"] += [{"id": f"gate-{trip.version}-{k}", "kind": "gate", "text": n}
                                  for k, n in enumerate(notes)]
                out["alerts"] += self._warnings(path, offset)
                if trip.offer:
                    plan = trip.offer["plan"]
                    out["offer"] = {"id": trip.offer["id"], "saving_s": round(trip.offer["saving_s"]),
                                    "eta_s": round(plan.eta_s), "coords": self.coords(plan.path)}
                    out["alerts"].append({"id": f"offer-{trip.offer['id']}", "kind": "offer"})
            elif not record["arrived"]:
                lost = {} if trip.gps_ok else {"withdrawn": True}  # a route was taken away while the position is unknown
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
                    out.append({"id": f"warn-{update.source_id}-{update.state}",
                                "kind": "partial" if update.state == PARTIAL else "warning",
                                "road": net.edges[edge].name, "type": update.why})
                    break
        return sorted(out, key=lambda a: a["id"])

    def hospitals(self):
        return {"hospitals": self.env.hospitals(), "note": HOSPITAL_NOTE}


def compass(bearing):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((bearing + 22.5) // 45) % 8]
