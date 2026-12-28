"""What V1 asks from outside, each behind its own small interface, so that a provider can be added or left out alone.

Navigation (a route), traffic (speed on a road), incidents (what is reported on the roads), maps (what a screen may draw).
Where an ambulance is comes from v1/tracking.py, not from a provider.
"""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Protocol

EMPTY_NOTE = "Nothing reported is not proof that the roads are clear."


@dataclass(frozen=True)
class Answer:
    """state: ok, switched_off (zero-cost mode), unconfigured, not_permitted, busy (our own limit), unavailable (no answer), refused (wrong key or rights), nothing."""
    provider: str
    state: str
    data: object = None
    why: str = ""
    asked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def ok(self):
        return self.state == "ok"

    def public(self):
        return {**asdict(self), "asked_at": self.asked_at.isoformat()}


@dataclass(frozen=True)
class Route:
    provider: str
    distance_m: float
    duration_s: float
    has_traffic: bool  # True: the time already counts traffic, so no delay may be added to it
    geometry: list | None = None  # [lon, lat]; None where the provider's terms do not let us draw it on our maps


class NavigationProvider(Protocol):
    def routes(self, points: list, alternatives: bool = False) -> Answer: ...


class TrafficProvider(Protocol):
    def flow(self, lat: float, lon: float) -> Answer: ...


class IncidentProvider(Protocol):
    def incidents(self, bbox: dict) -> Answer: ...


class MapProvider(Protocol):
    def map_config(self) -> dict: ...


def with_delays(route, delays_s):
    """Travel time with reported delays. Google's time has traffic in it already: adding TomTom's delays would count it twice."""
    return route.duration_s if route.has_traffic else route.duration_s + sum(d for d in delays_s if d)
