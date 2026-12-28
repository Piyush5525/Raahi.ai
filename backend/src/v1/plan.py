"""Ways between two hospitals as one provider gives them, and what is said about them. A preview: nobody is sent anywhere by it.

One provider for each map: Google's ways for the Google map, Mapbox's for the Mapbox map (their terms do not allow anything else), our own
engine (ways.py) for the OpenStreetMap and 3D maps. The rules below are fixed, no AI:
  small or unconfirmed report on the way   said, the way stays
  road that our operator closed            shown; another way of the same provider is taken, or it is said that there is none
  heavy traffic                            the provider's own ways are compared; another is named, not taken, and only if it saves enough
  no traffic information                   said; never taken for a clear road
"""
import hashlib
import math
import threading
from concurrent.futures import Future
from dataclasses import replace
from datetime import datetime, timezone

from api_service import Refused
from v1.roads import CFG

RULE = CFG["advice"]
LABEL = "PROTOTYPE PREVIEW. Not an ambulance route: no hospital entrance is verified, and the times are for ordinary cars."
NAMES = {"google": "Google Routes", "mapbox": "Mapbox Directions"}


def bearing(a, b):
    return math.degrees(math.atan2((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0])) % 360


def runs_along(path, line):
    """Does the way run over the middle of this road, in the direction of the road? Both are lists of [lat, lon]."""
    k = max(1, len(line) // 2)
    a, b = line[k - 1], line[k]
    middle, way = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), bearing(a, b)
    wide = 111_320 * math.cos(math.radians(middle[0]))
    flat = lambda p: ((p[1] - middle[1]) * wide, (p[0] - middle[0]) * 111_320)
    for p, q in zip(path, path[1:]):
        (x, y), (u, v) = flat(p), flat(q)
        long = (u - x) ** 2 + (v - y) ** 2
        t = 0 if not long else max(0, min(1, -(x * (u - x) + y * (v - y)) / long))
        if math.hypot(x + t * (u - x), y + t * (v - y)) <= RULE["touch_m"] and long and abs((bearing(p, q) - way + 180) % 360 - 180) < 45:
            return True
    return False


class Once:
    """Two people who ask the same at the same moment share one request. Nothing is kept afterwards: the providers do not allow it."""

    def __init__(self):
        self.lock, self.asking = threading.Lock(), {}

    def do(self, key, work):
        with self.lock:
            future, mine = self.asking.get(key), False
            if not future:
                future, mine = self.asking.setdefault(key, Future()), True
        if mine:
            try:
                future.set_result(work())
            except BaseException as error:
                future.set_exception(error)
            finally:
                with self.lock:
                    self.asking.pop(key, None)
        return future.result(timeout=30)


def same_way(a, b, near_m=40):
    """Is b the way a, give or take? Nine of ten points of the shorter list lie near the other line."""
    small, line = (a, b) if len(a) <= len(b) else (b, a)
    hits = 0
    for lat, lon in small:
        wide, best = 111_320 * math.cos(math.radians(lat)), math.inf
        for p, q in zip(line, line[1:]):
            x, y, u, v = (p[1] - lon) * wide, (p[0] - lat) * 111_320, (q[1] - lon) * wide, (q[0] - lat) * 111_320
            long = (u - x) ** 2 + (v - y) ** 2
            t = 0 if not long else max(0, min(1, -(x * (u - x) + y * (v - y)) / long))
            best = min(best, math.hypot(x + t * (u - x), y + t * (v - y)))
        hits += best <= near_m
    return bool(small) and hits >= 0.9 * len(small)


class Plans:
    def __init__(self, hub, flow, min_saving_s):
        """flow: the workflow, for the hospitals and the road status that our operators set."""
        self.hub, self.flow, self.min_saving_s, self.once, self.seen = hub, flow, min_saving_s, Once(), (None, [])

    def obstructions(self):
        """Every road that a person marked, with its line: [{kind: closed | partial | warning, road, line, why, sure}].
        sure: False if another road runs beside, above or below it in the same direction, so that a provider's line may be on that one."""
        service = self.flow.service
        with service.lock:
            service.sync()
            engine = service.env.engine
            state, net = engine.board.state(), engine.router.net
            mark = hashlib.sha1(repr(sorted((i, v[0], v[2]) for i, v in state.items())).encode()).hexdigest()[:12]
            if self.seen[0] != mark:
                self.seen = mark, [self._mark(service.env, net, engine.router.unusable, i, v) for i, v in state.items() if v[0] != "clear"]
            return self.seen[1]

    @staticmethod
    def _mark(env, net, unusable, i, value):
        edge = net.edges[i]
        middle = edge.line.interpolate(0.5, normalized=True)
        beside = [j for j in map(int, net.tree.query(middle, predicate="dwithin", distance=RULE["touch_m"])) if j != i and j not in unusable and {net.edges[j].u, net.edges[j].v}.isdisjoint({edge.u, edge.v})
                  and abs((net.edges[j].bearing(net.edges[j].length / 2) - edge.bearing(edge.length / 2) + 180) % 360 - 180) < 45]
        return {"kind": value[0], "road": edge.name or "unnamed road", "line": [[round(lat, 6), round(lon, 6)] for lon, lat in env.pilot.lonlat[i]], "why": value[2] or "", "sure": not beside}

    def road_status(self):
        """What people have said about the roads, for every map: marks on roads and the reports behind them. Nobody is named."""
        service = self.flow.service
        marks = self.obstructions()
        keep = ("id", "type", "status", "road_state", "lat", "lon", "road", "direction", "age_s")
        with service.lock:
            by = {i.incident_id: next((d["role"] for d in reversed(service._mine(i)) if d["action"] in ("close", "partial", "open", "reopen")), None) for i in service.incidents}
        found = [{**{k: i[k] for k in keep}, "decided_by": by.get(i["id"])} for i in service.list_incidents() if i["status"] in ("unverified", "verified", "closed", "needs_review", "reopened")]
        return {"mark": self.seen[0], "obstructions": marks, "reports": found, "as_of": now()}

    def plan(self, provider, origin, destination, current=()):
        """current: the line that the person is looking at, so that it is kept unless there is a reason."""
        hospitals = self.flow.store.hospitals()
        if origin == destination:
            raise Refused(422, "choose two different hospitals")
        if origin not in hospitals or destination not in hospitals:
            raise Refused(404, "no such hospital")
        a, b = ((hospitals[h]["lat"], hospitals[h]["lon"]) for h in (origin, destination))
        source, name = self.hub.google if provider == "google" else self.hub.mapbox, NAMES[provider]
        marks = self.obstructions()
        answer = self.once.do((provider, origin, destination, self.seen[0]), lambda: self._ask(provider, source, a, b, marks))
        out = {"provider": provider, "provider_name": name, "state": answer.state, "why": answer.why, "origin": origin, "destination": destination, "mark": self.seen[0],
               "calculated_at": answer.asked_at.astimezone(timezone.utc).isoformat(), "operational": False, "label": LABEL, "routes": [], "current": None, "advice": [], "obstructions": [],
               "time_kind": "traffic-aware estimate of the provider", "observed_at": None, "observed_why": f"{name} does not publish when it observed the traffic", "calm_kind": "without traffic" if provider == "google" else "usual for this hour, from the past"}
        if not answer.ok:
            out["advice"] = [{"kind": "unavailable", "text": f"{name} gave no route: {answer.why or answer.state}."}]
            return out
        out["routes"], out["current"], out["advice"] = advise([self._judge(r, marks) for r in answer.data], self.min_saving_s, name, list(current))
        out["obstructions"] = [m for m in marks if any(runs_along(r["path"], m["line"]) for r in out["routes"])]
        return out

    def _ask(self, provider, source, a, b, marks):
        answer = source.plan(a, b)
        if provider != "mapbox" or not answer.ok:
            return answer
        shut = [m["line"][len(m["line"]) // 2] for m in marks if m["kind"] == "closed"]
        on = [p for p, m in zip(shut, (m for m in marks if m["kind"] == "closed")) if any(runs_along(r["path"], m["line"]) for r in answer.data)]
        if not on or not all(self._judge(r, marks)["blocked_by"] for r in answer.data):
            return answer
        around = source.plan(a, b, [tuple(p) for p in on])  # once more, for a way round what our operator closed
        free = [r for r in around.data if not self._judge(r, marks)["blocked_by"]] if around.ok else []
        return replace(answer, data=[*free, answer.data[0]])

    @staticmethod
    def _judge(r, marks):
        on = [m for m in marks if runs_along(r["path"], m["line"])]
        roads = lambda *kinds: list(dict.fromkeys(m["road"] for m in on if m["kind"] in kinds))
        delay = None if r["calm_seconds"] is None else r["seconds"] - r["calm_seconds"]
        return {**r, "delay_s": delay, "coverage": coverage(r), "blocked_by": roads("closed"), "blocked_sure": all(m["sure"] for m in on if m["kind"] == "closed"), "doubtful": roads("partial", "warning")}


def coverage(r):
    """How much of the way, by length, the provider gives congestion detail for. One rounding, and the rest is what is left of 100, so that the two always
    add up. None: it cannot be measured. It says nothing about whether the travel time counts traffic."""
    if r["unknown_share"] is None or not r.get("coverage_measured", True):
        return None
    known = math.floor(100 * (1 - r["unknown_share"]) + 0.5)
    return {"known_pct": known, "unknown_pct": 100 - known, "of": "length of the route"}


def minutes(seconds):
    return max(1, round(seconds / 60))


def congested(r):
    return (r.get("jam_share") or 0) >= RULE["heavy_share"] or bool(r["calm_seconds"]) and r["seconds"] >= RULE["slow_share"] * r["calm_seconds"]


def advise(routes, min_saving_s, name, current=()):
    """(the ways by time, those that our operator closed last; the id of the way to look at; what to tell the person, most important first).

    The way to look at is the one the person had, else the shortest in time. It changes only for a verified closure; for time alone another
    way is named but not chosen, and only if it saves enough, so that two like ways never take turns."""
    routes, out = sorted(routes, key=lambda r: (bool(r["blocked_by"]), r["seconds"])), []
    shortest = min(routes, key=lambda r: r["metres"])
    routes = [{"id": n, "shortest": r is shortest, **r} for n, r in enumerate(routes)]
    mine = next((r for r in routes if len(current) > 1 and same_way(current, r["path"])), None)
    if len(current) > 1 and not mine:
        out.append({"kind": "changed", "text": f"{name} no longer offers the route you had. The fastest estimated route is shown."})
    now_at, best = mine or routes[0], routes[0]
    blocked = next((r for r in ([mine] if mine else routes) if r["blocked_by"]), None)
    if blocked:
        may = "" if blocked["blocked_sure"] else " It may be the road beside, above or below: look at the map."
        roads = ", ".join(blocked["blocked_by"])
        if best["blocked_by"]:
            out.append({"kind": "no_route", "text": f"{roads}: closed, as our operator verified. {name} gives no route around it.{may} Ask the operator."})
        elif now_at is blocked:
            now_at = best
            out.append({"kind": "blocked", "text": f"{roads}: closed, as our operator verified. {name} does not know this closure, so another of its routes is shown.{may}"})
        else:
            out.append({"kind": "blocked", "text": f"{roads}: closed, as our operator verified. The routes that use it are listed last.{may}"})
    saving = now_at["seconds"] - best["seconds"]
    if now_at is not best and not best["blocked_by"] and saving >= max(min_saving_s, RULE["min_share"] * now_at["seconds"]):
        out.append({"kind": "faster", "route": best["id"], "text": f"{'Heavy traffic on this route. ' if congested(now_at) else ''}The route via {', '.join(best['by']) or 'other roads'} is about {minutes(saving)} min shorter in time. You choose."})
    elif congested(now_at) and not now_at["blocked_by"]:
        out.append({"kind": "keep", "text": "Heavy traffic, but no other route is clearly faster. The route stays."})
    if now_at["doubtful"]:
        out.append({"kind": "verify", "text": f"Unconfirmed or partly blocked: {', '.join(now_at['doubtful'])}. The route stays. An operator should check the report."})
    small, shut = [i for i in now_at["incidents"] if not i["closed"]], [i for i in now_at["incidents"] if i["closed"]]
    if shut:
        out.append({"kind": "verify", "text": f"{name} reports a closed road on this route: {shut[0]['description'] or shut[0]['category']}. Nobody here has checked it."})
    if small:
        out.append({"kind": "warn", "text": f"{name} reports {len(small)} on this route, the road is open: {small[0]['description'] or small[0]['category']}. The route stays."})
    unknown, part = now_at["unknown_share"], coverage(now_at)
    if unknown is not None and unknown > RULE["unknown_share"]:
        share = f"{part['unknown_pct']}% of this route" if part else "this route; coverage unknown"
        out.append({"kind": "no_traffic", "text": f"{name} publishes no congestion detail for {share}. That does not mean that the road is clear, nor that the travel time ignores traffic."})
    elif now_at["calm_seconds"] is None:
        out.append({"kind": "no_traffic", "text": f"{name} gave no time to compare with, so the delay by traffic is not known. That does not mean that the road is clear."})
    return routes, now_at["id"], out


def now():
    return datetime.now(timezone.utc).isoformat()
