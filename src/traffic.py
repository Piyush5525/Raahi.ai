"""One traffic picture for routing: a speed, its source and its age for every road segment.

Best first: SIMULATED traffic set in the demo, TomTom live traffic (not used, see docs/tomtom_terms.md),
bus speed of the last 15 minutes, then the base speed (usual bus, road-type median or assumption).
"""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import yaml

from route_engine import Speed

CFG = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "route.yaml").read_text(encoding="utf-8"))
SIMULATED = "SIMULATED traffic"
TOMTOM_WHY = "not used: TomTom's terms exclude turn-by-turn navigation and health-critical use"


class Traffic:
    def __init__(self, base, cfg=CFG["traffic"]):
        """base: one Speed per segment, without anything live."""
        self.base, self.cfg = list(base), cfg
        self.recent = {}  # segment -> (Speed, when the newest bus in it passed)
        self.simulated = {}  # segment -> "slow" or "heavy"

    def set_recent(self, recent):
        self.recent = dict(recent)

    def simulate(self, segments, level):
        for i in segments:
            if level == "clear":
                self.simulated.pop(i, None)
            else:
                self.simulated[i] = level

    def speeds(self, now):
        out = list(self.base)
        for i, (speed, newest) in self.recent.items():
            age = now - newest
            if age <= timedelta(minutes=self.cfg["recent_max_age_min"]):
                out[i] = replace(speed, age_s=round(age.total_seconds()))
        for i, level in self.simulated.items():
            kmh = self.base[i].kmh * self.cfg["simulated_share"][level]
            out[i] = Speed(kmh, kmh, kmh, SIMULATED, 0)
        return out

    def slowed(self, segments, now):
        """Of these, the ones clearly slower than normal."""
        speeds = self.speeds(now)
        return {i for i in segments if speeds[i].kmh < self.base[i].kmh * self.cfg["slow_share"]}

    def shares(self, now, lengths):
        """source -> share of road length."""
        metres = {}
        for speed, length in zip(self.speeds(now), lengths):
            metres[speed.source] = metres.get(speed.source, 0.0) + length
        return {source: m / sum(lengths) for source, m in sorted(metres.items())}

    def status(self, now):
        ages = [s.age_s for s in self.speeds(now) if s.source == "a recent bus"]
        return [{"source": "TomTom live traffic", "used": False, "why": TOMTOM_WHY},
                {"source": "recent bus speed", "used": bool(ages), "segments": len(ages),
                 "age_s": min(ages) if ages else None},
                {"source": "usual bus or road-type speed", "used": True}]
