"""Ways between two hospitals on our own road map: compared for real, or planned for the SIMULATION.

What is told to a person follows fixed rules, no AI:
  verified closure ahead       that segment, in that direction, is left out; another way is shown, or it is said that there is none
  unverified report ahead      a warning and a request to check it; the route stays
  small accident, road open    a warning; the route stays
  heavy traffic                ways are compared; another one is recommended only if it saves enough (route.yaml, reroute.min_saving_s)
A recommendation never changes a route by itself: a person accepts it.

The simulation has an engine of its own. It never touches the real road status, the reports, the database or any alert.
Speeds are ASSUMPTIONS by kind of road. Nothing here is validated for ambulances.
"""
import threading
from copy import copy
from dataclasses import replace

from shapely.geometry import Point

from api_service import UNNAMED, Refused, compass
from eta_network import turn
from route_engine import Board, CLOSED, ETA_LABEL, NO_ROUTE, PARTIAL, WARNING, Update
from v1.roads import CFG

SPEEDS = "Assumed speeds by kind of road, not measured and not legal limits."
RULE = CFG["simulation"]
STRETCH_M = 400  # simulated traffic and road works reach this far along the road, each way
KINDS = {"accident": "accident, road open", "unverified": "unverified accident report", "congestion": "heavy traffic", "works": "road works", "closed": "road closed"}


def main_roads(net, path, most=3):
    """The named roads that make up most of a way, in driving order."""
    metres = {}
    for i in path:
        if net.edges[i].name:
            metres[net.edges[i].name] = metres.get(net.edges[i].name, 0) + net.edges[i].length
    long = sorted(metres, key=metres.get, reverse=True)[:most]
    return [name for name in metres if name in long]


def on_path(net, state, path, offset, wanted):
    """Names of the roads ahead whose status is one of these."""
    out = []
    for n, i in enumerate(path):
        status, where, _ = state.get(i, (None, None, ""))
        if status in wanted and not (n == 0 and where is not None and where <= offset) and (net.edges[i].name or UNNAMED) not in out:
            out.append(net.edges[i].name or UNNAMED)
    return out


class Ways:
    def __init__(self, flow):
        self.flow, self.service, self.env = flow, flow.service, flow.service.env
        self.lock, self._own = threading.Lock(), None

    def points(self, path):
        out = []
        for i in path:
            for lon, lat in self.env.pilot.lonlat[i]:
                point = [round(lat, 6), round(lon, 6)]
                if not out or out[-1] != point:
                    out.append(point)
        return out

    def _ends(self, engine, *ids):
        if ids[0] == ids[1]:
            raise Refused(422, "choose two different hospitals")
        hospitals, nodes = self.flow.store.hospitals(), []
        for h in ids:
            if h not in hospitals:
                raise Refused(404, "no such hospital")
            node = engine.snap(self.env.xy(hospitals[h]["lat"], hospitals[h]["lon"]))
            if node is None:
                raise Refused(422, f"{hospitals[h]['name']} is too far from a mapped road")
            nodes.append(node)
        return nodes

    # ---- the real road status ------------------------------------------------------------------

    def compare(self, origin, destination):
        engine = self.env.engine
        with self.service.lock:
            self.service.sync()
            start, goal = self._ends(engine, origin, destination)
            state, plan = engine.board.state(), engine.route(goal, origin=start)
            closed, instead = [i for i, s in state.items() if s[0] == CLOSED], None
            if closed:  # would the way be another one if every road were open?
                every = dict(engine.costs({}))
                free = engine.router.search(engine._starts(start, None, every, {}), goal, every)
                instead = free and on_path(engine.router.net, state, free[1], 0.0, (CLOSED,))
            advice = []
            if instead and plan.ok:
                advice.append({"kind": "closure_avoided", "text": f"Verified closure on {', '.join(instead)}: these routes go around it."})
            if not plan.ok:
                advice.append({"kind": "no_route", "text": plan.message[:1].upper() + plan.message[1:] + "."})
            unsure = on_path(engine.router.net, state, plan.path, 0.0, (WARNING, PARTIAL)) if plan.ok else []
            if unsure:
                advice.append({"kind": "verify", "text": f"Unconfirmed or partly blocked: {', '.join(unsure)}. The route is kept. An operator should check the report."})
            found = sorted([plan, *plan.alternatives], key=lambda p: (round(p.eta_s), p.metres)) if plan.ok and plan.path else []  # by time, like the ways of the providers
            routes = [{**self._route(engine, n, p), "chosen": p is plan} for n, p in enumerate(found)]
        return {"mode": "route_preview", "operational": False, "origin": origin, "destination": destination, "routes": routes, "advice": advice,
                "closed": [self.points([i]) for i in closed], "speeds": SPEEDS, "label": ETA_LABEL, "traffic_included": False}

    def _route(self, engine, n, plan):
        return {"id": n, "coords": self.points(plan.path), "metres": round(plan.metres), "eta_s": round(plan.eta_s), "eta_low_s": round(plan.eta_low_s),
                "eta_high_s": round(plan.eta_high_s), "by": main_roads(engine.router.net, plan.path), "gates": len(plan.gates), "warnings": plan.warnings}

    def case_route(self, username, role, case_id):
        """The line behind the arrival estimate of a case, for whoever may see the case."""
        with self.flow.lock:
            case = self.flow._mine(username, role, case_id)
            guide = self.flow._guide(case) if case["ambulance"] and case["status"] == "open" else None
            if not guide:
                return {"case_id": case_id, "coords": [], "to": None, "estimate": None}
            return {"case_id": case_id, "coords": [[round(a, 6), round(b, 6)] for a, b in guide["path"]], "to": guide["estimate"]["to"],
                    "on_road_map": guide["estimate"]["method"] == "road_map", "estimate": guide["estimate"]}

    # ---- the SIMULATION ------------------------------------------------------------------------

    @property
    def own(self):
        """An engine for the simulation alone: the same roads and gates, but its own speeds, road status and marks."""
        if self._own is None:
            with self.service.lock:
                own = copy(self.env.engine)
                own.router = copy(own.router)
                self._calm = list(self.service.traffic.base)
                own.router.speeds = self._calm
                own.router.vmax = max(s.kmh for s in self._calm) / 3.6
                own.board, own.marks, own.delays, own.live, own.slow = Board(), {}, {}, set(), set()
                own.normal, own.reach, own.believed, own._timed, own._calm = None, None, frozenset(), ([], {}), (None, None)
            self._own = own
        return self._own

    def road_at(self, lat, lon):
        """The nearest road, once for each direction it is driven in."""
        with self.lock:
            engine = self.own
            net, point = engine.router.net, Point(self.env.xy(lat, lon))
            near = sorted((net.edges[i].line.distance(point), i) for i in map(int, net.tree.query(point, predicate="dwithin", distance=60)) if i not in engine.router.unusable)
            if not near:
                raise Refused(404, "no road that a vehicle may use is near that point")
            first = near[0][1]
            both = [first, *(i for _, i in near if i != first and net.reverse_of(first, i))][:2]
            return {"segments": [self._segment(net, i) for i in both], "simulated": True}

    def _segment(self, net, i):
        e = net.edges[i]
        return {"edge": i, "road": e.name or UNNAMED, "direction": compass(e.bearing(e.length / 2)), "coords": self.points([i]), "metres": round(e.length)}

    def _stretch(self, net, edge, unusable):
        """The segment and the same road before and after it, in the same direction."""
        out = [edge]
        for ahead in (True, False):
            at, left = edge, STRETCH_M
            while left > 0:
                here = net.edges[at]
                options = net.out.get(here.v, ()) if ahead else net.into.get(here.u, ())
                angle = lambda j: turn(here.bearing(here.length), net.edges[j].bearing(0)) if ahead else turn(net.edges[j].bearing(net.edges[j].length), here.bearing(0))
                go = [j for j in options if j not in out and j not in unusable and net.edges[j].name == here.name and not net.reverse_of(at, j) and angle(j) < 45]
                if not go:
                    break
                at = min(go, key=angle)
                out.append(at)
                left -= net.edges[at].length
        return out

    def simulate(self, body):
        """The best ways from a hospital, or from where the simulated ambulance is, under the simulated events. Keeps nothing."""
        with self.lock:
            engine = self.own
            router, net = engine.router, engine.router.net
            known = lambda i: 0 <= i < len(net.edges) and i not in router.unusable
            at, now = body["at"], body["current"]
            if not all(known(i) for i in [*(e["edge"] for e in body["events"]), *now, *([at["edge"]] if at else [])]):
                raise Refused(422, "no such road segment in this map; start the simulation again")
            if now and any(net.edges[a].v != net.edges[b].u for a, b in zip(now, now[1:])):
                raise Refused(422, "the current route is not joined up")
            start, goal = self._ends(engine, body["origin"], body["destination"])
            speeds, shown, updates, delays = list(self._calm), [], [], {}
            for n, e in enumerate(body["events"]):
                kind, name = e["kind"], f"sim-{n}"
                edges = self._stretch(net, e["edge"], router.unusable) if kind in ("congestion", "works") else [e["edge"]]
                shown.append({"id": e["id"], "kind": kind, "what": KINDS[kind], "edges": edges, "coords": self.points([e["edge"]]) if len(edges) == 1 else None,
                              "lines": [self.points([i]) for i in edges], "road": net.edges[e["edge"]].name or UNNAMED, "direction": self._segment(net, e["edge"])["direction"]})
                if kind in ("congestion", "works"):
                    share = RULE["heavy_share" if kind == "congestion" else "works_share"]
                    for i in edges:  # of two events on one road the slower one counts, not both
                        s = self._calm[i]
                        if s.kmh * share < speeds[i].kmh:
                            speeds[i] = replace(s, kmh=s.kmh * share, low_kmh=s.low_kmh * share, high_kmh=s.high_kmh * share, source="SIMULATED traffic")
                    updates.append(Update(name, 1, "clear", tuple(edges)))
                elif kind == "closed":
                    updates.append(Update(name, 1, CLOSED, tuple(edges), KINDS[kind], tuple(net.edges[i].length / 2 for i in edges)))
                else:
                    updates.append(Update(name, 1, WARNING, tuple(edges), KINDS[kind], tuple(net.edges[i].length / 2 for i in edges)))
                    if kind == "accident":
                        delays[name] = {"edges": {i: net.edges[i].length / 2 for i in edges}, "seconds": RULE["accident_delay_s"], "sure": True, "type": "accident", "weak": False}
            slow = {i for i, s in enumerate(speeds) if s is not self._calm[i]}
            delays = {k: d for k, d in delays.items() if not slow & set(d["edges"])}  # the slow speed already holds the delay
            try:
                router.speeds, engine.delays = speeds, delays
                for u in updates:
                    engine.board.apply(u)
                on = (at["edge"], min(at["offset"], net.edges[at["edge"]].length), tuple(at["before"])) if at else None
                plan = engine.route(goal, on=on) if on else engine.route(goal, origin=start)
                routes = [self._simulated(engine, n, p) for n, p in enumerate([plan, *plan.alternatives])] if plan.ok and plan.path else []
                advice, present = self._advice(engine, plan, now, on[1] if on else 0.0, body["events"], shown)
            finally:
                router.speeds, engine.delays = self._calm, {}
                engine.board.latest.clear()
        return {"mode": "simulation", "simulated": True, "operational": False, "routes": routes, "present": present, "advice": advice, "events": shown, "speeds": SPEEDS, "label": "SIMULATED. " + ETA_LABEL}

    def _simulated(self, engine, n, plan):
        """A way with the seconds of each segment, so that the screen can move a vehicle along it."""
        return {**self._route(engine, n, plan), "legs": self._legs(engine, plan.path, plan.start_offset)}

    def _legs(self, engine, path, start):
        net, state, legs = engine.router.net, engine.board.state(), []
        for k, i in enumerate(path):
            offset = start if k == 0 else 0.0
            seconds = engine.time_of([i], offset, state)[0]
            legs.append({"edge": i, "road": net.edges[i].name, "metres": round(net.edges[i].length, 1), "from": round(offset, 1), "seconds": round(float(seconds), 1), "coords": self.points([i])})
        return legs

    def _advice(self, engine, plan, now, offset, events, shown):
        """[what to tell the person, most important first], and the present route judged under the events."""
        net, state = engine.router.net, engine.board.state()
        path = now or plan.path
        shut = on_path(net, state, path, offset, (CLOSED,)) if now else []
        seconds = None if shut or not path else engine.time_of(path, offset, state)[0]
        present = {"passable": not shut, "eta_s": None if seconds is None else round(float(seconds)), "metres": round(sum(net.edges[i].length for i in path) - offset),
                   "legs": self._legs(engine, path, offset)} if now else None
        # an event without a coming place on the route is not on it; the first segment counts only if its middle is still ahead
        ahead = {i for n, i in enumerate(path) if n or net.edges[i].length / 2 > offset}
        here = {e["kind"] for e in shown if ahead & set(e["edges"])}
        saving = 0 if seconds is None or not plan.ok else float(seconds) - plan.eta_s
        out = []
        if not plan.ok:
            out.append({"kind": "no_route", "confirm": False, "text": NO_ROUTE[:1].upper() + NO_ROUTE[1:] + "."})
        elif shut:
            out.append({"kind": "reroute", "confirm": True, "text": f"{', '.join(shut)} is closed ahead (simulated, verified). A way around it was found."})
        elif now and here & {"congestion", "works"} and saving >= engine.cfg["reroute"]["min_saving_s"]:
            out.append({"kind": "faster", "confirm": True, "saving_s": round(saving), "text": f"Slow road ahead. Another way saves about {max(1, round(saving / 60))} min."})
        if not shut and "unverified" in here:
            out.append({"kind": "verify", "confirm": False, "text": "Unverified accident report ahead. The route stays. An operator must check it."})
        if not shut and "accident" in here:
            out.append({"kind": "warn", "confirm": False, "text": "Small accident ahead, the road is open. Drive with care. The route stays."})
        if not out and here & {"congestion", "works"}:
            out.append({"kind": "keep", "confirm": False, "text": "Slow road ahead, but no other way is clearly faster. The route stays."})
        if not out and any(e["kind"] == "closed" for e in events) and not now:
            out.append({"kind": "closure_avoided", "confirm": False, "text": "The closed road is not used."})
        return out, present
