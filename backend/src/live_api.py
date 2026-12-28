"""Live operation: who drives what, where the drivers' phones are, what the hospitals can take, and the figures of the overview.

Every figure comes from a record or is missing with a reason. Nothing here is estimated, simulated or filled in.
"""
import re
from datetime import datetime, timedelta

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict, Field

import arrival
import workflow_text as words
from api_service import Refused
from workflow_api import AmbulanceType, Equipment, Need

PLATE = re.compile(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{4}|\d{2}BH\d{4}[A-Z]{1,2}")  # Indian number plates, without spaces
ENOUGH = 5  # finished transfers before an average means anything
AVERAGE_OF = 50  # ... and of how many of the newest
OPEN_REPORTS = ("unverified", "verified", "needs_review")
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
    def __init__(self, flow):
        self.flow, self.store, self.service = flow, flow.store, flow.service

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

    def capacity(self, username):
        org = self.store.org(username)
        told, hours = self.flow.capacity.get(org), self.flow.cfg["capacity_stale_h"]
        old = bool(told) and self.flow.now() - datetime.fromisoformat(told["at"]) > timedelta(hours=hours)
        return {"hospital": self.store.hospitals()[org]["name"], "told": told, "state": "never told" if not told else "too old" if old else "current", "valid_hours": hours,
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
            out.append({"id": name, "label": label, "value": value, "kind": kind, "source": source, "why": why, "as_of": now})

        everyone = role in ("operator", "authority", "ambulance_service")
        org = self.store.org(username)
        column, value = {"sending_hospital": ("sending", org), "receiving_hospital": ("receiving", org), "driver": ("driver", username)}.get(role, (None, None))
        with flow.lock:
            cases = self.store.cases(column, value, limit=1000)
            running = [c for c in cases if c["status"] in ("open", "waiting_for_confirmation")]
            done = [c for c in cases if c["status"] in ("closed", "closed_unconfirmed")]
            whose = "all hospitals" if everyone else "your part"
            add("hospitals", "Registered hospitals", len(self.store.hospitals()), "static", "hospital records")
            add("pending", "Waiting for an answer or an ambulance", sum(c["answer"]["state"] != "accepted" and c["answer"]["state"] != "accepted_with_limits" or not c["ambulance"] for c in running),
                "live", f"transfer records, {whose}")
            add("active", "Transfers in progress", len(running), "live", f"transfer records, {whose}")
            add("completed", "Completed transfers", len(done), "historical", f"transfer records, {whose}")
            minutes = [m["total"] for c in done[:AVERAGE_OF] if "total" in (m := flow._minutes(c, self.store.steps(c["id"])))]
            enough = len(minutes) >= ENOUGH
            add("average", "Average time of a completed transfer (min)", round(sum(minutes) / len(minutes), 1) if enough else None, "historical", "step times of completed transfers",
                None if enough else f"needs at least {ENOUGH} completed transfers; there are {len(minutes)}")
            if everyone:
                fleet = flow.fleet()
                add("ambulances", "Registered ambulances", len(fleet), "live", "ambulance records")
                add("available", "Ambulances without a job", sum(a["free"] for a in fleet), "live", "ambulance and transfer records")
                add("assigned", "Ambulances with a job", sum(not a["free"] for a in fleet), "live", "ambulance and transfer records")
                people = self.drivers()
                add("connected", "Drivers connected now", sum(d["tracking"]["connected"] for d in people), "live", "open connections of the driver screen")
                add("sharing", "Drivers sharing their place now", sum(d["tracking"]["state"] == "live" for d in people), "live", "GPS of the drivers' devices")
        if role in ("operator", "authority"):
            found = [i for i in self.service.list_incidents() if i["status"] in OPEN_REPORTS]
            add("incidents", "Open road reports", len(found), "live", "reports made in RAAHI")
            add("closures", "Verified road closures", sum(i["road_state"] == "closed" for i in found), "live", "operator decisions")
        own = None if everyone else [c["id"] for c in cases]
        recent = self.store.recent_audit(12, own)
        codes = {c["id"]: c["patient_code"] for c in cases} if role not in ("operator", "authority") else {}
        return {"figures": out, "recent": [{"at": r["at"], "by": r["role"], "action": r["action"], "case": codes.get(r["target"])} for r in recent],
                "hidden": "Not shown, because nobody has measured it: lives saved, time saved, success rates, patient outcomes."}


def add(app, user, flow):
    live = Live(flow)

    def only(*roles):
        def check(who=Depends(user)):
            if who[1] not in roles:
                raise Refused(403, f"only for: {', '.join(roles)}")
            return who
        return Depends(check)

    @app.get("/v1/overview")
    def overview(who=Depends(user)):
        return live.overview(*who)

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
