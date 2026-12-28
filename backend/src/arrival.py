"""Arrival estimates, and the hospital shortlist. The old routing engine is used for nothing else here: Google Maps
does the navigation, so the ambulance may well drive another way than our estimate assumes.

ESTIMATES, NOT VALIDATED FOR AMBULANCES. The shortlist is plain rules, not AI, and staff always choose.
"""
import math
from datetime import timedelta

from route_engine import CLOSED
from workflow_text import NEEDS

LABEL = "estimate, not validated for ambulances"
SOURCES = {"a recent bus": "recent_bus", "b usual bus": "usual_bus", "c road-type median": "road_type_median",
           "d assumption": "assumption"}
M_PER_DEG = 111_320
KEEP_S = 30
OUTSIDE = "Outside our road map"


def metres(a, b):
    return math.hypot((b[0] - a[0]) * M_PER_DEG, (b[1] - a[1]) * M_PER_DEG * math.cos(math.radians(a[0])))


def bearing(a, b):
    east = (b[1] - a[1]) * math.cos(math.radians(a[0]))
    return math.degrees(math.atan2(east, b[0] - a[0])) % 360


def compass(degrees):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((degrees + 22.5) // 45) % 8]


def along(path, distance):
    """The point this many metres along a path of (lat, lon)."""
    for a, b in zip(path, path[1:]):
        length = metres(a, b)
        if distance <= length and length:
            part = distance / length
            return (a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part)
        distance -= length
    return tuple(path[-1])


def length(path):
    return sum(metres(a, b) for a, b in zip(path, path[1:]))


class Arrivals:
    def __init__(self, service, cfg):
        self.service, self.env, self.cfg = service, service.env, cfg
        self.kept = {}  # (a, b) -> (when, estimate): working one out keeps every other user waiting

    def closed(self):
        """The road segments that are closed now, as verified by an operator."""
        with self.service.lock:
            return frozenset(i for i, s in self.env.engine.board.state().items() if s[0] == CLOSED)

    def between(self, a, b):
        """From a to b, both (lat, lon): {"estimate": what may be shown, "path": points, "roads": [(name, metres)]}.
        Asked again for the same two places within half a minute, the same answer; `calculated_at` says from when."""
        now, key = self.service.clock(), (round(a[0], 5), round(a[1], 5), round(b[0], 5), round(b[1], 5))
        with self.service.lock:
            for old in [k for k, (at, _) in self.kept.items() if not timedelta(0) <= now - at < timedelta(seconds=KEEP_S)]:
                del self.kept[old]
            if key not in self.kept:
                self.kept[key] = now, self._between(a, b, now)
            found = self.kept[key][1]
            return {**found, "estimate": dict(found["estimate"])}  # the caller adds to it

    def _between(self, a, b, now):
        with self.service.lock:
            engine = self.env.engine
            origin, goal = engine.snap(self.env.xy(*a)), engine.snap(self.env.xy(*b))
            plan = None
            if origin is not None and goal is not None:
                plan = engine.route(goal, origin=origin, alternatives=False)
            if plan is None or not plan.ok or not plan.path:
                why = OUTSIDE if origin is None or goal is None else "Very near" if plan.ok else "No open way found on our road map"
                return self._straight(a, b, now, why)
            edges, speeds = engine.router.net.edges, engine.router.speeds
            ages = [speeds[i].age_s for i in plan.path if speeds[i].source == "a recent bus"]
            roads = [(edges[i].name, float(edges[i].length)) for i in plan.path]
            path = [tuple(p) for p in self.service.coords(plan.path)]
        shares = {SOURCES.get(k, k): round(float(v), 2) for k, v in plan.shares.items()}
        bus = self.env.bus_data_until() if hasattr(self.env, "bus_data_until") else None
        out = self._numbers(now, plan.eta_s, plan.eta_low_s, plan.eta_high_s, plan.metres)
        out.update(method="road_map", speed_sources=shares,
                   how="Shortest time on our own road map, using " + ", ".join(
                       f"{round(v * 100)}% {k.replace('_', ' ')}" for k, v in shares.items() if v >= .005)
                       + " speeds. No live traffic from Google.",
                   live_bus_age_min=[round(min(ages) / 60), round(max(ages) / 60)] if ages else None,
                   bus_data_until=bus.isoformat() if bus else None,
                   bus_data_age_h=round((now - bus).total_seconds() / 3600, 1) if bus else None)
        return {"estimate": out, "path": path, "roads": roads, "segments": list(plan.path)}

    def rough(self, a, b):
        """Without the road map, at once."""
        out = self._straight(a, b, self.service.clock())["estimate"]
        return {**out, "how": out["how"].replace(OUTSIDE, "Not the nearest ones, so not worked out on the road map")}

    def _straight(self, a, b, now, why=OUTSIDE):
        rule = self.cfg["off_map"]
        far = metres(a, b) * rule["detour"]
        seconds = {k: far / (rule[k] / 3.6) for k in ("kmh", "kmh_fast", "kmh_slow")}
        out = self._numbers(now, seconds["kmh"], seconds["kmh_fast"], seconds["kmh_slow"], far)
        out.update(method="straight_line", speed_sources={"assumption": 1.0}, live_bus_age_min=None, bus_data_until=None,
                   bus_data_age_h=None, how=f"{why}: straight line times {rule['detour']} at an assumed "
                                            f"{rule['kmh']} km/h. Very rough.")
        return {"estimate": out, "path": [tuple(a), tuple(b)], "roads": []}

    @staticmethod
    def _numbers(now, eta, low, high, far):
        return {"label": LABEL, "minutes": round(float(eta) / 60, 1), "minutes_low": round(float(low) / 60, 1),
                "minutes_high": round(float(high) / 60, 1), "distance_m": round(float(far)),
                "arrive_at": (now + timedelta(seconds=float(eta))).isoformat(), "calculated_at": now.isoformat()}

    def shortlist(self, hospitals, start, needs, leave_out=()):
        """Hospitals that have everything asked for first, then by estimated time. The rest follow with what they
        lack, so staff can still choose one of them."""
        out = []
        for h in hospitals.values():
            told = h.get("can")  # None: the hospital has not said what it can take, which is not the same as "nothing"
            if h["id"] in leave_out or told is not None and not h.get("asked") and not told.keys() - {"oxygen"}:  # a clinic with oxygen only sends patients
                continue
            asked = [n for n in needs if n != "other"]
            unknown = [n for n in asked if n not in (told or {})] if told is None or h.get("asked") else []
            missing = [n for n in asked if n not in unknown and not told.get(n)]
            found = self.between((start["lat"], start["lon"]), (h["lat"], h["lon"]))["estimate"]
            out.append({"id": h["id"], "name": h["name"], "lat": h["lat"], "lon": h["lon"], "matches": not missing and not unknown,
                        "missing": missing, "missing_text": [NEEDS[n] for n in missing], "unknown": unknown,
                        "ask_hospital": ["other"] if "other" in needs else [], "status": told or {},
                        "status_note": h.get("note") or "SIMULATED demo data, not real beds", "estimate": found})
        return sorted(out, key=lambda h: (not h["matches"], len(h["missing"]), len(h["unknown"]), h["estimate"]["minutes"]))
