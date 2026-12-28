"""Live operation: who drives what, where the drivers' phones are, what the hospitals can take, and the figures of the overview.

Every figure comes from a record or is missing with a reason. Nothing here is estimated, simulated or filled in.
"""
import re
import time
from datetime import datetime, timedelta

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

import arrival
import workflow_text as words
import simulator
from api_service import Refused
from route_engine import CLEAR
from v1 import sources
from v1.models import HospitalAccess
from workflow_api import AmbulanceType, Equipment, Need

PLATE = re.compile(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{4}|\d{2}BH\d{4}[A-Z]{1,2}")  # Indian number plates, without spaces
ENOUGH = 5  # finished transfers before an average means anything
AVERAGE_OF = 50  # ... and of how many of the newest
SEEN_S = 3600  # what a provider said longer ago than this says nothing about now
TO_CHECK = ("unverified", "needs_review")  # nobody has decided, or newer reports disagree with the decision
GROUP = {"ambulances": "fleet", "available": "fleet", "assigned": "fleet", "pending": "transfers", "active": "transfers", "completed": "transfers", "average": "transfers", "answers": "transfers", "no_ambulance": "transfers", "on_road": "transfers",
         "hospitals": "hospitals", "capacity_told": "hospitals", "access_verified": "hospitals", "to_check": "incidents", "incidents": "incidents", "closures": "incidents",
         "connected": "gps", "sharing": "gps", "stale": "gps", "tracked": "gps", "asked": "traffic"}
ONLY_LIVE = {"simulation": ("/v1/simulation/", "/api/demo/"), "trips": ("/trips",)}


class In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=80)


class AmbulanceIn(In):
    plate: str
    type: AmbulanceType
    equipment: list[Equipment] = Field(max_length=20)
    driver: str
    call_name: str = ""


class RetireIn(In):
    reason: str = Field(min_length=3)


class CapacityIn(In):
    can: dict[Need, int]


class DutyIn(In):
    sharing: bool
    lat: float | None = Field(None, ge=-90, le=90, allow_inf_nan=False)
    lon: float | None = Field(None, ge=-180, le=180, allow_inf_nan=False)
    age_s: float = Field(0, ge=0, le=86_400, allow_inf_nan=False)
    accuracy_m: float | None = Field(None, ge=0, le=100_000, allow_inf_nan=False)
    speed_kmh: float | None = Field(None, ge=0, le=400, allow_inf_nan=False)
    heading: float | None = Field(None, ge=0, le=360, allow_inf_nan=False)


class Live:
    def __init__(self, flow, hub=None):
        self.flow, self.store, self.service, self.hub = flow, flow.store, flow.service, hub

    def _audit(self, who, action, target, reason=""):
        self.service.store.add_audit(self.flow.now().isoformat(), who[0], who[1], action, target, reason)

    # ---- ambulances and drivers --------------------------------------------------

    def drivers(self):
        """Every driver account, its ambulance, and what is known about its phone."""
        duty, mine = self.store.duty(), {a["driver"]: a["id"] for a in self.store.ambulances().values() if not a.get("retired")}
        return [{"driver": u["username"], "ambulance": mine.get(u["username"]), **self.flow.whereabouts(duty.get(u["username"]), u["username"])}
                for u in sorted(self.service.store.dump_users(), key=lambda u: u["username"]) if u["role"] == "driver"]

    def register(self, who, body, plate=None):
        """A new ambulance, or a change of the one with this plate."""
        wanted = re.sub(r"[\s-]", "", body.plate).upper()
        if not PLATE.fullmatch(wanted):
            raise Refused(422, "give the number plate, for example HR 26 AB 1234")
        with self.flow.lock:
            known = self.store.ambulances()
            old = known.get(plate) if plate else None
            if plate and (not old or old.get("retired") or wanted != plate):
                raise Refused(404, "no such ambulance")
            if not plate and wanted in known and not known[wanted].get("retired"):
                raise Refused(409, "this ambulance is registered already")
            if wanted in self.store.busy():
                raise Refused(409, "this ambulance has a job; change it afterwards")
            if body.driver not in {d["driver"] for d in self.drivers()}:
                raise Refused(422, "there is no driver account with this name")
            self.flow._check_text({"call_name": body.call_name}, "call_name")
            row = {"id": wanted, "type": body.type, "equipment": list(dict.fromkeys(body.equipment)), "driver": body.driver, "driver_name": body.call_name.strip() or body.driver,
                   "registered_at": (old or {}).get("registered_at") or self.flow.now().isoformat(), "registered_by": who[0]}
            try:
                self.store.save_ambulance(row, new=wanted not in known)
            except ValueError as error:
                raise Refused(409, str(error)) from None
            self._audit(who, "ambulance_changed" if plate else "ambulance_registered", wanted)
        return next(a for a in self.flow.fleet() if a["id"] == wanted)

    def retire(self, who, plate, reason):
        """Out of service. The row stays, because finished transfers name it."""
        with self.flow.lock:
            a = self.store.ambulances().get(plate)
            if not a or a.get("retired"):
                raise Refused(404, "no such ambulance")
            if plate in self.store.busy():
                raise Refused(409, "this ambulance has a job")
            self.flow._check_text({"reason": reason}, "reason")
            self.store.save_ambulance({**a, "driver": f"retired:{plate}", "retired": self.flow.now().isoformat()}, new=False)
            self._audit(who, "ambulance_retired", plate, reason)
        return {"id": plate, "retired": True}

    # ---- the driver's phone --------------------------------------------------------

    def share(self, username, body):
        """The driver turns sharing on or off, or the phone sends where it is while there is no job."""
        now = self.flow.now()
        with self.flow.lock:
            kept = self.store.duty().get(username) or {"sharing": False, "since": None, "last": None}
            last = kept["last"]
            if body.lat is not None and body.lon is not None and body.sharing:
                service, at = self.service, now - timedelta(seconds=body.age_s)
                if arrival.metres(service.env.latlon(*service.env.engine.centre), (body.lat, body.lon)) > service.env.city["max_position_km"] * 1000:
                    raise Refused(422, "this position is far outside the city")
                if not last or at >= datetime.fromisoformat(last["at"]):
                    last = {"lat": body.lat, "lon": body.lon, "at": at.isoformat(), "received_at": now.isoformat(),
                            "accuracy_m": body.accuracy_m, "speed_kmh": body.speed_kmh, "heading": body.heading}
            if body.sharing != kept["sharing"]:
                self._audit((username, "driver"), "location_sharing_on" if body.sharing else "location_sharing_off", username)
            self.store.save_duty(username, body.sharing, kept["since"] if body.sharing and kept["sharing"] else now.isoformat(), last)
        return self.mine(username)

    def mine(self, username):
        kept = self.store.duty().get(username)
        return {"sharing": bool(kept and kept["sharing"]), "since": kept and kept["since"], "last": kept and kept["last"],
                "tracking": self.flow.whereabouts(kept, username)["tracking"], "stale_after_s": self.flow.cfg["position_stale_s"]}

    # ---- what a hospital can take ---------------------------------------------------

    def capacity_state(self, org):
        told = self.flow.capacity.get(org)
        old = bool(told) and self.flow.now() - datetime.fromisoformat(told["at"]) > timedelta(hours=self.flow.cfg["capacity_stale_h"])
        return told, "never told" if not told else "too old" if old else "current"

    def capacity(self, username):
        org = self.store.org(username)
        told, state = self.capacity_state(org)
        return {"hospital": self.store.hospitals()[org]["name"], "told": told, "state": state, "valid_hours": self.flow.cfg["capacity_stale_h"],
                "needs": [{"id": n, "label": label} for n, label in words.NEEDS.items() if n != "other"]}

    def tell_capacity(self, who, can):
        if any(not 0 <= n <= 500 for n in can.values()) or "other" in can:
            raise Refused(422, "numbers from 0 to 500; leave out what you do not know")
        org = self.store.org(who[0])
        with self.flow.lock:
            self.flow.capacity[org] = {"can": can, "at": self.flow.now().isoformat(), "by": who[0]}
            self.store.save_capacity(org, self.flow.capacity[org])
            self._audit(who, "capacity_told", org)
        return self.capacity(who[0])

    # ---- the overview -----------------------------------------------------------------

    def overview(self, username, role):
        """The figures this role may see. value None means "not known", and why says so: never a zero that nobody counted."""
        flow, now = self.flow, self.flow.now().isoformat()
        out = []

        def add(name, label, value, kind, source, why=None):
            out.append({"id": name, "group": GROUP[name], "label": label, "value": value, "kind": kind, "source": source, "why": why, "as_of": now})

        everyone = role in ("operator", "authority", "ambulance_service")
        org = self.store.org(username)
        column, value = {"sending_hospital": ("sending", org), "receiving_hospital": ("receiving", org), "driver": ("driver", username)}.get(role, (None, None))
        with flow.lock:
            cases = self.store.cases(column, value, limit=1000)
            running = [c for c in cases if c["status"] in ("open", "waiting_for_confirmation")]
            done = [c for c in cases if c["status"] in ("closed", "closed_unconfirmed")]
            whose = "all hospitals" if everyone else "your part"
            add("hospitals", "Registered hospitals", len(self.store.hospitals()), "static", "hospital records")
            add("pending", "Awaiting acceptance or ambulance", sum(c["answer"]["state"] != "accepted" and c["answer"]["state"] != "accepted_with_limits" or not c["ambulance"] for c in running),
                "live", f"transfer records, {whose}")
            add("active", "Transfers in progress", len(running), "live", f"transfer records, {whose}")
            add("answers", "Requests waiting for a hospital's answer", sum(c["answer"]["state"] == "waiting" for c in running), "live", f"transfer records, {whose}")
            add("no_ambulance", "Accepted, waiting for an ambulance", sum(c["answer"]["state"] in ("accepted", "accepted_with_limits") and not c["ambulance"] for c in running),
                "live", f"transfer records, {whose}")
            fleet = flow.fleet()
            live_now = {a["id"] for a in fleet if a.get("tracking", {}).get("state") == "live"}
            add("on_road", "Transfers with an ambulance", sum(bool(c["ambulance"]) for c in running), "live", f"transfer records, {whose}")
            add("tracked", "Transfers whose ambulance shares its position now", sum(bool(c["ambulance"]) and c["ambulance"]["id"] in live_now for c in running), "live", "GPS of the drivers' devices")
            add("completed", "Completed transfers", len(done), "historical", f"transfer records, {whose}")
            minutes = [m["total"] for c in done[:AVERAGE_OF] if "total" in (m := flow._minutes(c, self.store.steps(c["id"])))]
            enough = len(minutes) >= ENOUGH
            add("average", "Average completed transfer (min)", round(sum(minutes) / len(minutes), 1) if enough else None, "historical", "step times of completed transfers",
                None if enough else f"needs at least {ENOUGH} completed transfers; there are {len(minutes)}")
            if everyone:
                add("ambulances", "Registered ambulances", len(fleet), "live", "ambulance records")
                add("available", "Unassigned ambulances", sum(a["free"] for a in fleet), "live", "ambulance and transfer records")
                add("assigned", "Assigned ambulances", sum(not a["free"] for a in fleet), "live", "ambulance and transfer records")
                people = self.drivers()
                add("connected", "Drivers connected", sum(d["tracking"]["connected"] for d in people), "live", "open connections of the driver screen")
                add("sharing", "Active GPS tracking", sum(d["tracking"]["state"] == "live" for d in people), "live", "GPS of the drivers' devices")
                add("stale", "GPS signal lost", sum(d["tracking"]["state"] == "stale" for d in people), "live", "drivers who share, without a new position")
        if role != "driver":  # the road status itself is open to all of them
            add("closures", "Verified road closures", sum(i["road_state"] == "closed" for i in self.service.list_incidents()), "live", "decisions of operators and the authority")
        if role in ("operator", "authority"):
            found = [i for i in self.service.list_incidents() if i["status"] in ("unverified", "verified", "needs_review", "closed")]
            add("to_check", "Reports awaiting verification", sum(i["status"] in TO_CHECK for i in found), "live", "reports made in RAAHI")
            add("incidents", "Active road reports", sum(i["status"] in TO_CHECK or i["road_state"] != "clear" for i in found), "live", "reports made in RAAHI")
        told = [self.capacity_state(h)[1] for h in self.store.hospitals()]
        add("capacity_told", "Hospitals with current capacity", told.count("current"), "live", "what each hospital told")
        ready = self.verified_access()
        add("access_verified", "Hospitals with a verified ambulance entrance", ready, "static", "checks by an operator", None if ready is not None else "the hospital database did not answer")
        own = None if everyone else [c["id"] for c in cases]
        recent = self.store.recent_audit(12, own)
        codes = {c["id"]: c["patient_code"] for c in cases} if role not in ("operator", "authority") else {}
        return {"figures": out, "recent": [{"at": r["at"], "by": r["role"], "action": r["action"], "case": codes.get(r["target"])} for r in recent],
                "hidden": "Not shown, because nobody has measured it: lives saved, time saved, success rates, patient outcomes."}


    # ---- ambulances on the road, for the people who watch the roads ----------------------

    def moving(self):
        """Every ambulance with a job: where it is, its way, and the road reports on it. Nothing about the patient, not even the code."""
        flow, service, out = self.flow, self.service, []
        with flow.lock:
            for case in flow.store.cases(status="open"):
                if not case["ambulance"]:
                    continue
                guide, (position, eta), (target, to) = flow._guide(case), flow.live(case), flow._target(case)
                ahead = set(guide.get("segments") or []) if guide else set()
                with service.lock:
                    met = [i.incident_id for i in service.incidents if ahead and service.road_state(i) != CLEAR and ahead & set(service.where(i)[1][0])]
                out.append({"ambulance": case["ambulance"]["id"], "to": to, "place": target["name"], "position": position,
                            "eta": eta and {k: eta[k] for k in ("minutes", "minutes_low", "minutes_high", "distance_m")},
                            "coords": [[round(a, 6), round(b, 6)] for a, b in guide["path"]] if guide else [], "reports": met})
        return {"ambulances": sorted(out, key=lambda a: a["ambulance"]), "as_of": flow.now().isoformat()}

    # ---- the state of the system --------------------------------------------------------

    def verified_access(self):
        """How many hospitals have an entrance that an operator verified; None if the database does not say."""
        if not self.hub:
            return None
        try:
            with self.hub.database() as s:
                return s.scalar(select(func.count(func.distinct(HospitalAccess.hospital_id))).where(HospitalAccess.status == "verified", HospitalAccess.kind != "exit_gate"))
        except Refused:
            return None

    def system(self, role):
        """One line for each part, each with its own state and when that was seen. Nothing is asked from outside for this.
        state: good, caution, bad, or unknown when nobody can say."""
        now, out = self.flow.now(), []

        def add(name, label, state, text, at=None):
            out.append({"id": name, "label": label, "state": state, "text": text, "at": at})

        started = time.perf_counter()
        try:
            with self.hub.database() as s:
                s.execute(select(1))
            add("database", "Database", "good", f"Answers in {max(1, round((time.perf_counter() - started) * 1000))} ms", now.isoformat())
        except Refused:
            add("database", "Database", "bad", "Does not answer", now.isoformat())
        n = self.flow.screens
        add("websocket", "Live connection (WebSocket)", "good" if n else "unknown", f"{n} screen{'' if n == 1 else 's'} connected" if n else "Ready; no screen is connected", now.isoformat())
        rows = {p["id"]: p for p in sources.listing(self.hub)}
        for name in ("google", "mapbox", "mappls"):
            p = rows[name]
            last, old = p["last"], p["last"] and (now - datetime.fromisoformat(p["last"]["at"])).total_seconds() > SEEN_S
            state = "unknown" if self.hub.off(name) or not last or old else "good" if last["state"] == "working" else "bad"
            words_ = "Switched off. Live traffic unavailable" if self.hub.off(name) else "No key is set" if not p["configured"] else "Not asked yet" if not last else ("Last answer worked" if last["state"] == "working" else f"Last answer: {last['why'] or last['state']}") + (", some time ago" if old else "")
            add(f"traffic_{name}", f"Traffic: {p['name'].split(' (')[0]}", state, words_, last and last["at"])
        add("incidents", "Incident data", "caution", "Reports made in RAAHI only. No city-wide provider of accidents or closures is connected.")
        if role in ("operator", "authority", "ambulance_service"):
            people = self.drivers()
            live, lost = (sum(d["tracking"]["state"] == s for d in people) for s in ("live", "stale"))
            add("gps", "GPS", "good" if live else "caution" if lost else "unknown", f"{live} active, {lost} lost" if live or lost else "No device is sharing its position", now.isoformat())
        seen = [("the last road report", max((r.received_at for i in list(self.service.incidents) for r in i.reports), default=None)), ("the last recorded action", next((datetime.fromisoformat(r["at"]) for r in self.store.recent_audit(1)), None))]
        newest = max(((at, what) for what, at in seen if at), default=None)
        add("freshness", "Data freshness", "good" if newest else "unknown", f"Newest record: {newest[1]}" if newest else "No operational record yet", newest and newest[0].isoformat())
        return {"parts": out, "as_of": now.isoformat()}


def add(app, user, flow, hub=None):
    live = Live(flow, hub)

    @app.get("/v1/system")
    def system(who=Depends(user)):
        return live.system(who[1])

    def only(*roles):
        def check(who=Depends(user)):
            if who[1] not in roles:
                raise Refused(403, f"only for: {', '.join(roles)}")
            return who
        return Depends(check)

    @app.get("/v1/overview")
    def overview(who=Depends(user)):
        return live.overview(*who)

    @app.get("/v1/roads/ambulances")
    def moving(who=only("operator", "authority")):
        return live.moving()

    @app.get("/v1/drivers")
    def drivers(who=only("ambulance_service")):
        return {"drivers": live.drivers()}

    @app.post("/v1/ambulances", status_code=201)
    def register(body: AmbulanceIn, who=only("ambulance_service")):
        return live.register(who, body)

    @app.post("/v1/ambulances/{plate}")
    def change(plate: str, body: AmbulanceIn, who=only("ambulance_service")):
        return live.register(who, body, plate)

    @app.post("/v1/ambulances/{plate}/retire")
    def retire(plate: str, body: RetireIn, who=only("ambulance_service")):
        return live.retire(who, plate, body.reason)

    @app.get("/v1/driver/location")
    def my_location(who=only("driver")):
        return live.mine(who[0])

    @app.post("/v1/driver/location")
    def share(body: DutyIn, who=only("driver")):
        return live.share(who[0], body)

    @app.get("/v1/hospital/capacity")
    def capacity(who=only("receiving_hospital")):
        return live.capacity(who[0])

    door = simulator.Door()

    @app.get("/v1/simulator")
    def simulator_state(who=only(*simulator.ROLES)):
        """Whether the separate simulator runs on this computer. Nothing is simulated here."""
        return door.state()

    @app.post("/v1/simulator/start")
    def simulator_start(who=only(*simulator.ROLES)):
        """Starts the separate simulator on this computer. It takes up to a minute; ask GET /v1/simulator until it runs."""
        return {"started": door.start(), "port": door.port}

    @app.post("/v1/simulator/pass")
    def simulator_pass(who=only(*simulator.ROLES)):
        """Opens the simulator without a second sign-in: good once, for a minute."""
        return {"ticket": simulator.make_pass(*who)}

    @app.post("/v1/hospital/capacity")
    def tell(body: CapacityIn, who=only("receiving_hospital")):
        return live.tell_capacity(who, body.can)


def refuse_demo(app):
    """The simulator and the older guided drives answer 403 here, whatever screen asks."""
    from fastapi.responses import JSONResponse

    @app.middleware("http")
    async def refuse(request, call_next):
        path = request.url.path
        if path.startswith(ONLY_LIVE["simulation"]):
            return JSONResponse({"detail": "there is no simulation in live operation"}, status_code=403)
        if path.startswith(ONLY_LIVE["trips"]) and request.method == "POST":
            return JSONResponse({"detail": "guided driving is switched off: no route here is checked for ambulances"}, status_code=403)
        return await call_next(request)
