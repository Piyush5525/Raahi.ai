"""Addresses for ways between hospitals, for the route of a case, and for the simulation: /v1/routes/compare, /v1/cases/{id}/route, /v1/simulation/*."""
import time
from collections import deque
from typing import Literal

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from api_service import Refused
from ways import KINDS, Ways

PER_MINUTE = 60  # for one user: each answer is some tenths of a second of work

HOSPITAL = r"^[A-Z]{1,3}-?\d{1,3}$"
Edge = Field(ge=0, le=10_000_000)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Event(Strict):
    id: int = Field(ge=0, le=1_000_000)
    kind: Literal[tuple(KINDS)]
    edge: int = Edge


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


def add(app, user, flow):
    ways, asked = Ways(flow), {}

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

    @app.get("/v1/simulation/road")
    def road(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), who=Depends(calm)):
        return ways.road_at(lat, lon)

    @app.post("/v1/simulation/plan")
    def plan(body: Simulation, who=Depends(calm)):
        return ways.simulate(body.model_dump())
