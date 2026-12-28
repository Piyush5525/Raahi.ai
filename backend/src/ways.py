"""Ways between two hospitals on our own road map: compared for real, or planned for the SIMULATION.

What is told to a person follows fixed rules, no AI:
  verified closure ahead       that segment, in that direction, is left out; another way is shown, or it is said that there is none
  unverified report ahead      a warning and a request to check it; the route stays
  small accident, road open    a warning; the route stays unless another way saves enough
  heavy traffic                ways are compared; another one is recommended only if it saves enough (route.yaml, reroute.min_saving_s)
A recommendation never changes a route by itself: a person accepts it. After a change, no other change is recommended for time for route.yaml's
reroute.wait_s, so that the drive does not go to and fro. The simulation says the numbers behind each decision.

The simulation has an engine of its own. It never touches the real road status, the reports, the database or any alert.
Speeds are ASSUMPTIONS by kind of road. Nothing here is validated for ambulances.
"""
import math
import threading
from copy import copy
from dataclasses import replace
from datetime import datetime, timedelta

from shapely.geometry import Point

from api_service import ON_ROUTE_M, SAME_ROAD_M, UNNAMED, Refused, compass
from eta_network import turn
from route_engine import Board, CLOSED, ETA_LABEL, NO_ROUTE, PARTIAL, WARNING, Update
from v1.roads import CFG

SHUT, SLOW = ("closed", "accident_closed"), ("congestion", "works", "partial")
SPEEDS = "Assumed speeds by kind of road, not measured and not legal limits."
RULE = CFG["simulation"]
WRONG_WAY_S = 180  # older places say nothing about where the vehicle is heading now
STRETCH_M = 400  # simulated traffic and road works reach this far along the road, each way
KINDS = {"accident": "accident, road open", "accident_closed": "accident, road closed", "partial": "road partly blocked", "unverified": "unverified accident report", "congestion": "heavy traffic", "works": "road works", "closed": "road closed"}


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

    @staticmethod
    def steps(engine, path, offset=0.0):
        """The turns of a way, each with the metres from its start. From the map alone: a turn may be forbidden or changed on the road."""
        edges, limit = [engine.router.net.edges[i] for i in path], engine.cfg["turns"]["angle_deg"]
        starts = [0.0]
        for e in edges:
            starts.append(starts[-1] + e.length)

        def change(first, second):  # how far the way turns between the end of one piece of road and the start of another
            return (second.bearing(0) - first.bearing(first.length) + 180) % 360 - 180

        def side(bend):
            return "uturn" if abs(bend) > 150 else "right" if bend > 0 else "left"

        out = []
        for m, action, road in engine.turn_list(path, offset):
            if action == "continue":  # a slip road without a name bends away little by little, but the driver turns where it begins
                n = k = min(range(len(edges)), key=lambda i: abs(starts[i] - offset - m))
                while k > 1 and not edges[k - 1].name and starts[n] - starts[k - 1] < 250:
                    k -= 1
                bend = change(edges[k - 1], edges[n]) if 0 < k < n else 0
                if abs(bend) > limit:
                    m, action = round(starts[k] - offset), side(bend)
                    while out and out[-1]["m"] >= m:
                        out.pop()
            elif out and action in ("left", "right") and out[-1]["turn"] == action and m - out[-1]["m"] <= 40:  # across a divided road: one turn, not two
                near = lambda metres: min(range(1, len(edges)), key=lambda i: abs(starts[i] - offset - metres))
                bend = change(edges[near(out[-1]["m"]) - 1], edges[near(m)])
                if abs(bend) > limit:
                    m, action = out.pop()["m"], side(bend)
            if m >= 0 and (road or action != "continue"):
                out.append({"m": m, "turn": action, "road": road or ""})
        return out

    def _route(self, engine, n, plan):
        return {"id": n, "steps": self.steps(engine, plan.path, plan.start_offset), "coords": self.points(plan.path), "metres": round(plan.metres), "eta_s": round(plan.eta_s), "eta_low_s": round(plan.eta_low_s),
                "eta_high_s": round(plan.eta_high_s), "by": main_roads(engine.router.net, plan.path), "gates": len(plan.gates), "warnings": plan.warnings}

    def case_route(self, username, role, case_id):
        """The line behind the arrival estimate of a case, for whoever may see the case."""
        with self.flow.lock:
            case = self.flow._mine(username, role, case_id)
            guide = self.flow._guide(case) if case["ambulance"] and case["status"] == "open" else None
            if not guide:
                return {"case_id": case_id, "coords": [], "to": None, "estimate": None, "traffic": None, "steps": [], "gates": [], "wrong_way": False}
            return {"case_id": case_id, "coords": [[round(a, 6), round(b, 6)] for a, b in guide["path"]], "to": guide["estimate"]["to"],
                    "on_road_map": guide["estimate"]["method"] == "road_map", "estimate": guide["estimate"], "traffic": self._traffic(guide),
                    "steps": self.steps(self.env.engine, guide["segments"]) if guide.get("segments") else [],
                    "gates": self.gates(guide), "wrong_way": self.wrong_way(case_id)}

    def gates(self, guide):
        """Mapped gates on the way that nobody has marked open: any of them may be locked."""
        engine = self.env.engine
        with self.service.lock:
            found = engine.gates_ahead(guide.get("segments") or [])
            return [{**self.service._gate(engine.gates[g]), "mark": engine.marks.get(g)} for g in found if engine.marks.get(g) != "open"]

    def wrong_way(self, case_id):
        """True when the last places of the phone run against a road, and no road beside it runs the way it is going.
        One or two noisy places never decide it: the later half must lie clearly behind the earlier half."""
        rules, net = self.env.engine.cfg["wrong_way"], self.env.engine.router.net
        since = self.flow.now() - timedelta(seconds=WRONG_WAY_S)
        track = [p for p in reversed(self.flow.store.track(case_id, rules["min_fixes"])) if datetime.fromisoformat(p["at"]) >= since]
        if len(track) < rules["min_fixes"]:
            return False
        at = [self.env.xy(p["lat"], p["lon"]) for p in track]
        half = len(at) // 2
        moves = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(at, at[half:])]
        east, north = sum(m[0] for m in moves) / len(moves), sum(m[1] for m in moves) / len(moves)
        if math.hypot(east, north) < rules["moved_m"] or not all(m[0] * east + m[1] * north > 0 for m in moves):
            return False
        heading, near = math.degrees(math.atan2(east, north)) % 360, net.candidates(*at[-1], ON_ROUTE_M)
        if not near or near[0][2] > SAME_ROAD_M:
            return False
        bends = [abs((net.edges[i].bearing(offset) - heading + 180) % 360 - 180) for i, offset, away, _ in near if away <= near[0][2] + SAME_ROAD_M]
        return min(bends) >= rules["angle_deg"]

    def _traffic(self, guide):
        """The colours of the line: only from live speeds. None for a straight line, which follows no road."""
        if not guide.get("segments"):
            return None
        with self.service.lock:
            edges = self.env.engine.router.net.edges
            return self.service.traffic.ahead(guide["segments"], [e.length for e in map(edges.__getitem__, guide["segments"])], self.service.clock())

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

    def _stretch(self, net, edge, unusable, reach=STRETCH_M):
        """The segment and the same road before and after it, in the same direction."""
        out = [edge]
        for ahead in (True, False):
            at, left = edge, reach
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
            speeds, shown, updates, delays, told = list(self._calm), [], [], {}, {}
            for n, e in enumerate(body["events"]):
                kind, name, level = e["kind"], f"sim-{n}", e.get("level")
                sides = [e["edge"], *((j for j in net.out.get(net.edges[e["edge"]].v, ()) if net.reverse_of(e["edge"], j) and j not in router.unusable) if e.get("both") else ())][:2]
                edges = [i for s in sides for i in (self._stretch(net, s, router.unusable, e.get("reach_m") or STRETCH_M) if kind in SLOW else [s])]
                shown.append({"id": e["id"], "kind": kind, "what": KINDS[kind], "level": (level or "severe") if kind == "congestion" else None, "edges": edges, "coords": self.points([e["edge"]]) if len(edges) == 1 else None,
                              "lines": [self.points([i]) for i in edges], "road": net.edges[e["edge"]].name or UNNAMED, "direction": self._segment(net, e["edge"])["direction"]})
                halves = tuple(net.edges[i].length / 2 for i in edges)
                if kind in SLOW:
                    share = {"works": RULE["works_share"], "partial": RULE["partial_share"], "congestion": RULE["levels"][level] if level else RULE["heavy_share"]}[kind]
                    for i in edges:  # of two events on one road the slower one counts, not both
                        s = self._calm[i]
                        if kind == "congestion":
                            told.setdefault(i, level or "severe")
                        if s.kmh * share < speeds[i].kmh:
                            speeds[i] = replace(s, kmh=s.kmh * share, low_kmh=s.low_kmh * share, high_kmh=s.high_kmh * share, source="SIMULATED traffic")
                    updates.append(Update(name, 1, "clear", tuple(edges)))
                elif kind in SHUT:
                    updates.append(Update(name, 1, CLOSED, tuple(edges), KINDS[kind], halves))
                else:
                    updates.append(Update(name, 1, WARNING, tuple(edges), KINDS[kind], halves))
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
                advice, present, decision = self._advice(engine, plan, now, on[1] if on else 0.0, body["events"], shown, body.get("since_change_s"))
            finally:
                router.speeds, engine.delays = self._calm, {}
                engine.board.latest.clear()
            # with everything calm again: how long the same ways take without what is simulated
            offset = on[1] if on else 0.0
            for way in [*routes, *([present] if present else [])]:
                edges = [leg["edge"] for leg in way["legs"]]
                way["delay_s"] = 0 if way["eta_s"] is None or not edges else max(0, round(way["eta_s"] - float(engine.time_of(edges, offset if on else way["legs"][0]["from"], {})[0])))
                for leg in way["legs"]:
                    leg["level"] = told.get(leg["edge"])  # None: nobody said anything about this road, so its traffic is not known
        return {"mode": "simulation", "simulated": True, "operational": False, "routes": routes, "present": present, "advice": advice, "decision": decision, "events": shown, "speeds": SPEEDS, "label": "SIMULATED. " + ETA_LABEL}

    def _simulated(self, engine, n, plan):
        """A way with the seconds of each segment, so that the screen can move a vehicle along it."""
        return {**self._route(engine, n, plan), "legs": self._legs(engine, plan.path, plan.start_offset)}

    def _legs(self, engine, path, start):
        net, state, legs = engine.router.net, engine.board.state(), []
        for k, i in enumerate(path):
            offset = start if k == 0 else 0.0
            seconds = engine.time_of([i], offset, state)[0] + (engine.router.turning(path[k - 1], i) if k else 0.0)
            legs.append({"edge": i, "road": net.edges[i].name, "metres": round(net.edges[i].length, 1), "from": round(offset, 1), "seconds": round(float(seconds), 1), "coords": self.points([i])})
        return legs

    def _advice(self, engine, plan, now, offset, events, shown, since=None):
        """[what to tell the person, most important first], the present route judged under the events, and the decision with its numbers."""
        net, state, rule = engine.router.net, engine.board.state(), engine.cfg["reroute"]
        path = now or plan.path
        shut = on_path(net, state, path, offset, (CLOSED,)) if now else []
        seconds = None if shut or not path else engine.time_of(path, offset, state)[0]
        present = {"passable": not shut, "eta_s": None if seconds is None else round(float(seconds)), "metres": round(sum(net.edges[i].length for i in path) - offset),
                   "legs": self._legs(engine, path, offset), "steps": self.steps(engine, path, offset)} if now else None
        # an event without a coming place on the route is not on it; the first segment counts only if its middle is still ahead
        ahead = {i for n, i in enumerate(path) if n or net.edges[i].length / 2 > offset}
        here = {e["kind"] for e in shown if ahead & set(e["edges"]) and e["level"] != "free"}
        slow = here & {*SLOW, "accident"}
        saving = 0 if seconds is None or not plan.ok else max(0.0, float(seconds) - plan.eta_s)
        needed = max(rule["min_saving_s"], RULE["min_share"] * float(seconds or 0))
        better, resting = bool(now) and saving >= needed, since is not None and since < rule["wait_s"]
        minutes = lambda s: f"{s / 60:.1f} min"
        out, choice, why = [], None, ""
        if not plan.ok:
            out.append({"kind": "no_route", "confirm": False, "text": NO_ROUTE[:1].upper() + NO_ROUTE[1:] + "."})
            choice, why = "none", "Every way to the hospital is closed in the simulation. No route is invented: the ambulance has to wait or go elsewhere."
        elif shut:
            out.append({"kind": "reroute", "confirm": True, "text": f"{', '.join(shut)} is closed ahead (simulated, verified). A way around it was found."})
            choice, why = "must", f"{', '.join(shut)} is closed ahead (simulated, confirmed), so it is left out. The best open way takes {minutes(plan.eta_s)}."
        elif better and not resting:
            if here != {"accident"}:  # for a small accident alone the advice stays a warning; the decision below names the quicker way
                out.append({"kind": "faster", "confirm": True, "saving_s": round(saving), "text": f"Slow road ahead. Another way saves about {max(1, round(saving / 60))} min."})
            choice, why = "offer", f"The present way takes {minutes(float(seconds))}, another one {minutes(plan.eta_s)}. That saves {minutes(saving)}, more than the {minutes(needed)} a change must bring."
        elif now and events:
            choice = "keep"
            if better:
                why = f"Another way would save {minutes(saving)}, but the route was changed {round(since)} s ago. It is not changed again for time within {rule['wait_s']} s, so that the drive does not go to and fro."
            elif saving >= 1:
                why = f"The present way takes {minutes(float(seconds))}. The best other one saves only {minutes(saving)}; a change must bring at least {minutes(needed)}."
            else:
                why = f"The present way takes {minutes(float(seconds))}, and no other one is quicker."
        if not shut and "unverified" in here:
            out.append({"kind": "verify", "confirm": False, "text": "Unverified accident report ahead. The route stays. An operator must check it."})
            why = f"Unverified report ahead: a warning only. The road is not treated as closed. {why}".strip()
        if not shut and "accident" in here:
            stays = "" if choice == "offer" else " The route stays."
            out.append({"kind": "warn", "confirm": False, "text": f"Small accident ahead, the road is open. Drive with care.{stays}"})
            why = f"Small accident ahead, the road is open. Drive with care. {why}".strip()
        if not out and slow:
            out.append({"kind": "keep", "confirm": False, "text": "Slow road ahead, but no other way is clearly faster. The route stays."})
        if not out and any(e["kind"] in SHUT for e in events) and not now:
            out.append({"kind": "closure_avoided", "confirm": False, "text": "The closed road is not used."})
        if now and not events and since is None and saving < needed:
            choice = None
        elif now and choice is None:  # for example after a road was opened again
            choice, why = ("offer", f"Every road is open again. Another way saves {minutes(saving)}, more than the {minutes(needed)} a change must bring.") if better and not resting else (
                "keep", f"Nothing slows the present way. It takes {minutes(float(seconds or 0))}, and a change would save {minutes(saving)}; it must bring at least {minutes(needed)}.")
        decision = {"choice": choice, "text": why, "present_s": None if seconds is None else round(float(seconds)), "best_s": round(plan.eta_s) if plan.ok else None,
                    "saving_s": None if seconds is None or not plan.ok else round(saving), "needed_s": round(needed)} if choice else None
        return out, present, decision
