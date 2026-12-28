"""One traffic picture for routing: a speed, its source and its age for every road segment.

Best first: SIMULATED traffic set in the demo, bus speed of the last 30 minutes, then the base speed (usual bus,
road-type median or assumption). No traffic company is used: none has given permission (other/docs/tomtom_terms.md).
"""
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import yaml

from route_engine import Speed

CFG = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "route.yaml").read_text(encoding="utf-8"))
SIMULATED = "SIMULATED traffic"
LIVE = (SIMULATED, "a recent bus")  # every other source is a usual or assumed speed: never call that clear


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

    def ahead(self, segments, lengths, now):
        """The traffic along a route, for its colours. segments: their numbers in driving order; lengths: metres of each.
        Kilometres count from the start of the route. Without a live speed a part is `unknown`, never `clear`."""
        speeds, parts, ages, km = self.speeds(now), [], [], 0.0
        for i, metres in zip(segments, lengths):
            speed, start = speeds[i], km
            km += metres / 1000
            if speed.source not in LIVE:
                level = "unknown"
            else:
                share = speed.kmh / self.base[i].kmh
                level = "heavy" if share < self.cfg["heavy_share"] else "slow" if share < self.cfg["slow_share"] else "clear"
                ages.append(speed.age_s or 0)
            if parts and parts[-1]["level"] == level:
                parts[-1]["toKm"] = round(km, 3)
            else:
                parts.append({"fromKm": round(start, 3), "toKm": round(km, 3), "level": level})
        return {"parts": parts, "simulated": any(speeds[i].source == SIMULATED for i in segments), "ageS": max(ages) if ages else None}

    def shares(self, now, lengths):
        """source -> share of road length."""
        metres = {}
        for speed, length in zip(self.speeds(now), lengths):
            metres[speed.source] = metres.get(speed.source, 0.0) + length
        return {source: m / sum(lengths) for source, m in sorted(metres.items())}

    def status(self, now):
        ages = [s.age_s for s in self.speeds(now) if s.source == "a recent bus"]
        return [{"source": "recent bus speed", "used": bool(ages), "segments": len(ages),
                 "age_s": min(ages) if ages else None},
                {"source": "usual bus or road-type speed", "used": True}]
