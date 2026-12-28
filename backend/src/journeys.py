"""Test journeys: how long an ordinary drive without a patient really took, against the time that was foretold. Only with consent.

The phone or browser counts the positions itself and sends numbers, never the places it passed. Kept: start, end, elapsed time, the foretold time
where it may be kept, how good the GPS was, and how far the drive left the foretold way. Not kept: any coordinate, the hospital, any patient.
Times of Google and Mapbox may not be stored: they are given once to the screen, which compares them and forgets them.
"""
import statistics
import uuid
from datetime import timedelta
from typing import Literal

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

import arrival
from api_service import Refused
from v1.models import Journey
from v1.roads import CFG

RULE = CFG["journeys"]
KEEP = tuple(RULE["may_store"])  # providers whose foretold time may be kept
NAMES = {"own": "RAAHI route engine", "google": "Google Routes", "mapbox": "Mapbox Directions"}
WHY_NOT = "its terms do not allow a stored time; it is compared on the screen of this journey only"


class In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=40)


class StartIn(In):
    consent: Literal[True]
    no_patient: Literal[True]
    destination: str = Field(pattern=r"^H\d{3}$")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    age_s: float = Field(ge=0, le=86_400, allow_inf_nan=False)
    also: Literal["google", "mapbox"] | None = None


class EndIn(In):
    """What the device counted. Nothing here says where it was."""
    finished: bool
    reached: bool = False
    elapsed_s: int = Field(ge=0, le=RULE["longest_h"] * 3600)
    fixes: int = Field(ge=0, le=100_000)
    accuracy_mean_m: float | None = Field(None, ge=0, le=100_000, allow_inf_nan=False)
    accuracy_worst_m: float | None = Field(None, ge=0, le=100_000, allow_inf_nan=False)
    gaps: int = Field(ge=0, le=10_000)
    gap_longest_s: int = Field(0, ge=0, le=RULE["longest_h"] * 3600)
    gap_total_s: int = Field(0, ge=0, le=RULE["longest_h"] * 3600)
    deviation_max_m: float | None = Field(None, ge=0, le=1_000_000, allow_inf_nan=False)


def usable(j):
    """Why a journey cannot be compared, or None. Such a journey stays in the list and out of the averages."""
    if j.state != "finished":
        return "not finished"
    if not j.reached:
        return "the device did not see the destination reached"
    if j.elapsed_s < RULE["shortest_s"]:
        return "too short to say anything"
    if j.elapsed_s and 1 - j.gap_total_s / j.elapsed_s < RULE["least_gps"]:
        return "GPS was missing for too much of it"
    return None


def errors(journeys):
    """For each provider what its foretold times were worth. An average only from enough journeys, and why not otherwise."""
    good = [j for j in journeys if not usable(j)]
    out, enough = [], RULE["min_valid"]
    for name in sorted({p for j in journeys for p in j.etas} | set(KEEP)):
        off = [(abs(j.elapsed_s - j.etas[name]), abs(j.elapsed_s - j.etas[name]) / j.elapsed_s) for j in good if name in j.etas]
        ok = len(off) >= enough
        out.append({"provider": name, "name": NAMES[name], "valid": len(off), "enough": ok, "mean_abs_s": round(statistics.mean(a for a, _ in off)) if ok else None,
                    "median_abs_s": round(statistics.median(a for a, _ in off)) if ok else None, "mean_pct": round(100 * statistics.mean(p for _, p in off), 1) if ok else None,
                    "why": None if ok else f"needs {enough} valid journeys; there {'is' if len(off) == 1 else 'are'} {len(off)}"})
    ranked = sorted((p for p in out if p["enough"]), key=lambda p: p["mean_abs_s"])
    return {"providers": out, "closest": ranked[0]["provider"] if len(ranked) > 1 and ranked[0]["mean_abs_s"] < ranked[1]["mean_abs_s"] else None, "needed": enough,
            "why": None if len(ranked) > 1 else "A comparison needs two providers with enough valid journeys whose times may be kept. " + f"Not kept: {NAMES['google']}, {NAMES['mapbox']} ({WHY_NOT})."}


class Journeys:
    def __init__(self, flow, hub):
        self.flow, self.hub = flow, hub

    @staticmethod
    def show(j):
        off = j.elapsed_s - j.etas["own"] if not usable(j) and "own" in j.etas else None  # a journey that does not count has no error
        return {"id": j.id, "state": j.state, "started_at": j.started_at.isoformat(), "ended_at": j.ended_at and j.ended_at.isoformat(), "elapsed_s": j.elapsed_s, "etas": j.etas,
                "abs_error_s": None if off is None else abs(off), "error_pct": None if off is None else round(100 * abs(off) / j.elapsed_s, 1), "fixes": j.fixes,
                "accuracy_mean_m": j.accuracy_mean_m, "accuracy_worst_m": j.accuracy_worst_m, "gaps": j.gaps, "gap_longest_s": j.gap_longest_s,
                "gps_share": round(max(0, 1 - j.gap_total_s / j.elapsed_s), 3) if j.elapsed_s and j.gap_total_s is not None else None,
                "deviation_max_m": j.deviation_max_m, "reached": j.reached, "valid": not usable(j), "why_not": usable(j)}

    def start(self, who, body):
        if body.age_s > RULE["fix_age_s"]:
            raise Refused(422, "the position is too old; wait for a new one")
        hospitals = self.flow.store.hospitals()
        if body.destination not in hospitals:
            raise Refused(404, "no such hospital")
        if who[1] == "driver" and any(c["status"] in ("open", "waiting_for_confirmation") for c in self.flow.store.cases("driver", who[0], limit=50)):
            raise Refused(409, "you have a transfer: a test journey is only for a drive without a patient")
        here, goal = (body.lat, body.lon), (hospitals[body.destination]["lat"], hospitals[body.destination]["lon"])
        if arrival.metres(here, goal) < 2 * RULE["near_m"]:
            raise Refused(422, "you are too near the destination to measure a journey")
        guide = self.flow.arrivals.between(here, goal)
        if guide["estimate"]["method"] != "road_map":
            raise Refused(422, "no way on the road map begins here; start on a road in Gurugram")
        with self.hub.database() as s:
            if s.scalar(select(Journey.id).where(Journey.username == who[0], Journey.state == "started")):
                raise Refused(409, "a journey of yours is still running; end it first")
            j = Journey(id=str(uuid.uuid4()), username=who[0], started_at=self.flow.now(), consented_at=self.flow.now(), state="started", etas={"own": round(guide["estimate"]["minutes"] * 60)})
            s.add(j)
            s.flush()
            out = self.show(j)
        other = None
        if body.also:
            answer = (self.hub.google if body.also == "google" else self.hub.mapbox).plan(here, goal)
            best = min((r["seconds"] for r in answer.data), default=None) if answer.ok else None
            other = {"provider": body.also, "name": NAMES[body.also], "seconds": best, "why": answer.why if best is None else WHY_NOT, "stored": False}
        return {"journey": out, "path": [[round(a, 6), round(b, 6)] for a, b in guide["path"]], "goal": list(goal), "near_m": RULE["near_m"], "gap_s": RULE["gap_s"], "other": other}

    def _mine(self, s, who, name):
        j = s.get(Journey, name)
        if not j or j.username != who[0]:
            raise Refused(404, "no such journey")
        return j

    def end(self, who, name, body):
        with self.hub.database() as s:
            j = self._mine(s, who, name)
            if j.state != "started":
                raise Refused(409, "this journey has ended")
            if body.elapsed_s > (self.flow.now() - j.started_at).total_seconds() + 60:
                raise Refused(422, "the journey cannot have taken longer than the time since it began")
            if body.gap_total_s > body.elapsed_s + 1:
                raise Refused(422, "the gaps cannot be longer than the journey")
            for k, v in body.model_dump(exclude={"finished"}).items():
                setattr(j, k, v)
            j.state, j.ended_at = "finished" if body.finished else "abandoned", j.started_at + timedelta(seconds=body.elapsed_s)
            s.flush()
            return self.show(j)

    def forget(self, who, name):
        """The person takes the consent back: the record goes."""
        with self.hub.database() as s:
            s.delete(self._mine(s, who, name))
        return {"id": name, "removed": True}

    def report(self, who):
        """My journeys, and for everybody the errors of all journeys together. Nobody else's journey is shown."""
        with self.hub.database() as s:
            every = list(s.scalars(select(Journey).order_by(Journey.started_at.desc()).limit(5000)))
            mine = [self.show(j) for j in every if j.username == who[0]][:100]
            return {"mine": mine, "running": next((j["id"] for j in mine if j["state"] == "started"), None), "all": sum(j.state == "finished" for j in every), **errors(every)}


def add(app, user, flow, hub):
    journeys = Journeys(flow, hub)

    def crew(who=Depends(user)):
        if who[1] not in ("driver", "operator", "ambulance_service"):
            raise Refused(403, "only for: driver, operator, ambulance_service")
        return who

    @app.get("/v1/journeys")
    def report(who=Depends(crew)):
        return journeys.report(who)

    @app.post("/v1/journeys", status_code=201)
    def start(body: StartIn, who=Depends(crew)):
        return journeys.start(who, body)

    @app.post("/v1/journeys/{name}/end")
    def end(name: str, body: EndIn, who=Depends(crew)):
        return journeys.end(who, name, body)

    @app.post("/v1/journeys/{name}/remove")
    def remove(name: str, who=Depends(crew)):
        return journeys.forget(who, name)
