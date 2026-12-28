"""Addresses for ways between hospitals, for the route of a case, and for the simulation: /v1/routes/compare, /v1/cases/{id}/route, /v1/simulation/*,
and with the providers of the maps: /v1/routes/plan, /v1/routes/mappls, /v1/roads/status, /v1/cases/{id}/road-check."""
import time
from collections import deque
from typing import Literal

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from api_service import Refused
from v1.plan import Plans
from ways import KINDS, RULE, Ways

PER_MINUTE = 60  # for one user: each answer is some tenths of a second of work

HOSPITAL = r"^[A-Z]{1,3}-?\d{1,3}$"
Edge = Field(ge=0, le=10_000_000)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Event(Strict):
    id: int = Field(ge=0, le=1_000_000)
    kind: Literal[tuple(KINDS)]
    edge: int = Edge
    level: Literal[tuple(RULE["levels"])] | None = None  # of simulated traffic
    both: bool = False  # also the other direction of the road
    reach_m: int | None = Field(default=None, ge=50, le=3000)  # how far along the road, each way


class At(Strict):
    edge: int = Edge
    offset: float = Field(ge=0, le=100_000, allow_inf_nan=False)
    before: list[int] = Field(default=[], max_length=10)


class Simulation(Strict):
    origin: str = Field(pattern=HOSPITAL)
    destination: str = Field(pattern=HOSPITAL)
    events: list[Event] = Field(default=[], max_length=20)
    at: At | None = None
    current: list[int] = Field(default=[], max_length=1500)
    since_change_s: float | None = Field(default=None, ge=0, le=1_000_000, allow_inf_nan=False)  # simulated seconds since the way was last changed


class Plan(Strict):
    provider: Literal["google", "mapbox"]
    origin: str = Field(pattern=HOSPITAL)
    destination: str = Field(pattern=HOSPITAL)
    current: list[tuple[float, float]] = Field(default=[], max_length=400)


def add(app, user, flow, hub=None):
    ways, asked = Ways(flow), {}
    if hub:
        plans = Plans(hub, flow, flow.service.env.engine.cfg["reroute"]["min_saving_s"])

    def calm(who=Depends(user)):
        """Not more than a person can ask for."""
        times, now = asked.setdefault(who[0], deque()), time.monotonic()
        while times and now - times[0] > 60:
            times.popleft()
        if len(times) >= PER_MINUTE:
            raise Refused(429, "too many route questions; wait a minute")
        times.append(now)
        return who

    @app.get("/v1/routes/compare")
    def compare(origin: str = Query(pattern=HOSPITAL), destination: str = Query(pattern=HOSPITAL), who=Depends(calm)):
        return ways.compare(origin, destination)

    @app.get("/v1/cases/{case_id}/route")
    def case_route(case_id: str, who=Depends(user)):
        return ways.case_route(*who, case_id)

    if hub:
        @app.post("/v1/routes/plan")
        def plan_of(body: Plan, who=Depends(calm)):
            return plans.plan(body.provider, body.origin, body.destination, body.current)

        @app.get("/v1/roads/status")
        def road_status(who=Depends(user)):
            return plans.road_status()

        @app.get("/v1/routes/mappls")
        def mappls(origin: str = Query(pattern=HOSPITAL), destination: str = Query(pattern=HOSPITAL), who=Depends(calm)):
            """Mappls' time with and without traffic, as numbers."""
            hospitals = flow.store.hospitals()
            if origin == destination or not {origin, destination} <= hospitals.keys():
                raise Refused(422, "choose two different hospitals")
            a, b = ((hospitals[h]["lat"], hospitals[h]["lon"]) for h in (origin, destination))
            return plans.once.do(("mappls", origin, destination), lambda: hub.mappls.compare(a, b))

        @app.get("/v1/cases/{case_id}/road-check")
        def road_check(case_id: str, who=Depends(calm)):
            """How far the phone's last places are from a mapped road. Mappls gets two to five places, and nothing that says whose they are."""
            if who[1] != "ambulance_service":
                raise Refused(403, "only for: ambulance_service")
            with flow.lock:
                flow._mine(*who, case_id)
                places = [(p["lat"], p["lon"]) for p in reversed(flow.store.track(case_id, 5))]
            found = hub.mappls.from_road(places)
            return {"provider": "mappls", "state": found.state, "why": found.why, "away_m": found.data["away_m"] if found.ok else None, "asked_at": found.asked_at.isoformat()}

    @app.get("/v1/simulation/road")
    def road(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), who=Depends(calm)):
        return ways.road_at(lat, lon)

    @app.post("/v1/simulation/plan")
    def plan(body: Simulation, who=Depends(calm)):
        return ways.simulate(body.model_dump())
