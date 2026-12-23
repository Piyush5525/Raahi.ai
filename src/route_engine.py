"""Routing for Raahi.ai: A* on the directed road network, road status, and one active trip.

Plain Python. Positions are metres (the map's projection). Safety rules that everything here keeps:
a verified closure and a banned turn are never used; no route is announced until it exists; if no legal
route exists, that is what is said. Times are estimates from bus speeds and assumptions, NOT validated
for ambulances.
"""
import heapq
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from eta_network import turn

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "route.yaml").read_text(encoding="utf-8"))
ETA_LABEL = "estimate, not validated for ambulances"
CLOSED, PARTIAL, WARNING, CLEAR = "closed", "partial", "warning", "clear"
NO_ROUTE = "no legal route: do not proceed on guidance, use crew judgement or call control"
NOT_SUPPORTED = "not supported: outside the pilot area or too far from a mapped road"


@dataclass(frozen=True)
class Speed:
    kmh: float
    low_kmh: float
    high_kmh: float
    source: str  # a recent bus, b usual bus, c road-type median, d assumption


@dataclass(frozen=True)
class Update:
    """One source's latest word about some directed road segments."""
    source_id: str
    seq: float  # larger is newer; an older or repeated one is ignored
    state: str  # closed, partial, warning, clear
    edges: tuple
    why: str = ""
    offsets: tuple = ()  # optional metres along each edge where the obstruction is


class Board:
    """The road status now. Several sources can speak about one road; the worst one counts."""
    ORDER = {CLOSED: 3, PARTIAL: 2, WARNING: 1, CLEAR: 0}

    def __init__(self):
        self.latest = {}  # source_id -> Update

    def apply(self, update):
        old = self.latest.get(update.source_id)
        if old is not None and update.seq <= old.seq:
            return False
        self.latest[update.source_id] = update
        return True

    def state(self):
        """edge -> (state, offset or None, why)."""
        out = {}
        for update in self.latest.values():
            if update.state == CLEAR:
                continue
            for n, edge in enumerate(update.edges):
                offset = update.offsets[n] if update.offsets else None
                new = (update.state, offset, update.why)
                if edge not in out or self.ORDER[update.state] > self.ORDER[out[edge][0]]:
                    out[edge] = new
                elif update.state == out[edge][0] and out[edge][1] is not None \
                        and (offset is None or offset > out[edge][1]):
                    out[edge] = new  # of two alike, keep the one that is furthest ahead (or of unknown place)
        return out


@dataclass
class Plan:
    ok: bool
    message: str
    path: list = field(default_factory=list)  # edge indices, the first possibly already partly driven
    start_offset: float = 0.0
    metres: float = 0.0
    eta_s: float = 0.0
    eta_low_s: float = 0.0
    eta_high_s: float = 0.0
    shares: dict = field(default_factory=dict)  # speed source -> share of length
    turns: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    alternatives: list = field(default_factory=list)
    label: str = ETA_LABEL


class Router:
    def __init__(self, network, speeds, banned=(), unusable=(), notes=None):
        """speeds: one Speed per edge. banned: tuples of edges that may not be driven in that order.
        unusable: edges never driven (barrier, no access)."""
        self.net = network
        self.speeds = list(speeds)
        self.unusable = set(unusable)
        self.notes = notes or {}  # edge -> something the crew should be told if the route uses it
        self.banned = {tuple(b) for b in banned}
        self.prefixes = {b[:k] for b in self.banned for k in range(1, len(b))}
        self.head = [e.line.coords[0] for e in network.edges]
        self.tail = [e.line.coords[-1] for e in network.edges]
        self.node_xy = {}
        for i, e in enumerate(network.edges):
            self.node_xy[e.u], self.node_xy[e.v] = self.head[i], self.tail[i]
        self.dead_ends = {v for v in self.node_xy
                          if len({network.edges[i].v for i in network.out.get(v, ())}) <= 1}
        self.vmax = max(s.kmh for s in self.speeds) / 3.6

    def seconds(self, i, factor=1.0):
        return self.net.edges[i].length / (self.speeds[i].kmh / 3.6) / factor

    def state_after(self, history):
        """What must be remembered about the edges already driven, for banned sequences."""
        for k in range(len(history)):
            if tuple(history[k:]) in self.prefixes:
                return tuple(history[k:])
        return ()

    def follow(self, edge, memory, nxt):
        """The new memory if nxt may be driven after edge, else None."""
        a, b = self.net.edges[edge], self.net.edges[nxt]
        if a.u == b.v and a.v == b.u and a.v not in self.dead_ends:
            return None  # U-turns only where there is no other way on
        sequence = (memory or (edge,)) + (nxt,)
        if any(sequence[k:] in self.banned for k in range(len(sequence) - 1)):
            return None
        return self.state_after(sequence)

    def search(self, starts, goal, costs, use_heuristic=True):
        """starts: [(cost so far, edge, memory)] with the edge already counted. Returns (cost, edges) or None.
        costs: edge -> seconds, or missing when the edge must not be used."""
        gx, gy = self.node_xy[goal]

        def bound(i):  # never more than the real remaining time: straight line at the fastest speed anywhere
            if not use_heuristic:
                return 0.0
            x, y = self.tail[i]
            return math.hypot(x - gx, y - gy) / self.vmax

        best, parent, queue = {}, {}, []
        for cost, edge, memory in starts:
            state = (edge, memory)
            best[state], parent[state] = cost, None
            heapq.heappush(queue, (cost + bound(edge), cost, edge, memory))
        while queue:
            _, cost, edge, memory = heapq.heappop(queue)
            if cost > best[edge, memory]:
                continue
            if self.net.edges[edge].v == goal:
                path, state = [], (edge, memory)
                while state:
                    path.append(state[0])
                    state = parent[state]
                return cost, path[::-1]
            for nxt in self.net.out.get(self.net.edges[edge].v, ()):
                if nxt not in costs:
                    continue
                remember = self.follow(edge, memory, nxt)
                if remember is None:
                    continue
                state, new = (nxt, remember), cost + costs[nxt]
                if new < best.get(state, math.inf):
                    best[state], parent[state] = new, (edge, memory)
                    heapq.heappush(queue, (new + bound(nxt), new, nxt, remember))
        return None


class Engine:
    def __init__(self, router, centre=(0.0, 0.0), radius_m=1e9, cfg=CFG):
        self.router, self.centre, self.radius, self.cfg = router, centre, radius_m, cfg
        self.board = Board()
        self.places = self._main_nodes()
        self.place_xy = np.array([router.node_xy[n] for n in self.places])

    def _main_nodes(self):
        """Nodes of the largest part of the map where every place can reach every other (ignoring closures)."""
        import networkx as nx

        graph = nx.DiGraph((e.u, e.v) for i, e in enumerate(self.router.net.edges) if i not in self.router.unusable)
        return sorted(max(nx.strongly_connected_components(graph), key=len), key=str)

    def snap(self, xy):
        """The road node a place is taken to be at, or None if it is not supported."""
        if math.dist(xy, self.centre) > self.radius:
            return None
        distance = np.hypot(*(self.place_xy - xy).T)
        n = int(distance.argmin())
        return self.places[n] if distance[n] <= self.cfg["places"]["snap_m"] else None

    def costs(self, state=None):
        """Seconds per usable edge under the current road status. Verified closures are simply absent."""
        state = self.board.state() if state is None else state
        factor = self.cfg["status"]["partial_speed_factor"]
        out = {}
        for i in range(len(self.router.net.edges)):
            status = state.get(i, (CLEAR,))[0]
            if status != CLOSED and i not in self.router.unusable:
                out[i] = self.router.seconds(i, factor if status == PARTIAL else 1.0)
        return out

    def _starts(self, origin, on, costs, state):
        """Where the search begins: at a node, or part way along the edge being driven."""
        if on is None:
            return [(costs[i], i, self.router.state_after((i,))) for i in self.router.net.out.get(origin, ())
                    if i in costs]
        edge, offset, history = on
        status, where, _ = state.get(edge, (CLEAR, None, ""))
        if status == CLOSED and (where is None or where > offset):
            return []  # the closure is ahead on this very road, and there is no legal way off before it
        length = self.router.net.edges[edge].length
        factor = self.cfg["status"]["partial_speed_factor"] if status == PARTIAL else 1.0
        rest = self.router.seconds(edge, factor) * max(length - offset, 0.0) / length
        return [(rest, edge, self.router.state_after((*history, edge)))]

    def route(self, goal, origin=None, on=None, alternatives=True, use_heuristic=True):
        """goal, origin: road nodes. on: (edge, metres along it, edges driven before it) for a moving vehicle."""
        state = self.board.state()
        costs = self.costs(state)
        starts = self._starts(origin, on, costs, state)
        found = self.router.search(starts, goal, costs, use_heuristic) if starts else None
        if on is None and origin == goal:
            return Plan(True, "already there", shares={})
        if found is None:
            return Plan(False, NO_ROUTE)
        plan = self.describe(found[1], on[1] if on else 0.0, state)
        if alternatives:
            plan.alternatives = self._alternatives(starts, goal, costs, state, plan)
        return plan

    def _alternatives(self, starts, goal, costs, state, best):
        rules, net = self.cfg["alternatives"], self.router.net
        accepted, out, inflated = [set(best.path)], [], dict(costs)
        for path in [best.path]:
            for i in path:
                if i in inflated:  # the edge being driven may be closed behind the vehicle
                    inflated[i] *= rules["penalty"]
        for _ in range(2 * rules["count"]):
            found = self.router.search(starts, goal, inflated)
            if found is None or len(out) == rules["count"]:
                break
            path = found[1]
            length = sum(net.edges[i].length for i in path)
            shared = max(sum(net.edges[i].length for i in path if i in other) for other in accepted) / length
            plan = self.describe(path, best.start_offset, state)
            if shared <= rules["max_shared"] and plan.eta_s <= best.eta_s * rules["max_slower"]:
                accepted.append(set(path))
                out.append(plan)
            for i in path:
                if i in inflated:
                    inflated[i] *= rules["penalty"]
        return out

    def time_of(self, path, offset, state):
        """(estimate, fast, slow) seconds and metres per speed source for driving a path."""
        eta = low = high = 0.0
        metres = {}
        factor = self.cfg["status"]["partial_speed_factor"]
        for n, i in enumerate(path):
            length = self.router.net.edges[i].length - (offset if n == 0 else 0.0)
            speed = self.router.speeds[i]
            f = factor if state.get(i, (CLEAR,))[0] == PARTIAL else 1.0
            eta += length / (speed.kmh * f / 3.6)
            low += length / (speed.high_kmh * f / 3.6)
            high += length / (speed.low_kmh * f / 3.6)
            metres[speed.source] = metres.get(speed.source, 0.0) + length
        return eta, low, high, metres

    def warnings_on(self, path, offset, state):
        out = []
        for n, i in enumerate(path):
            note = self.router.notes.get(i)
            if note and note not in out:
                out.append(note)
            status, where, why = state.get(i, (CLEAR, None, ""))
            if status in (WARNING, PARTIAL) and not (n == 0 and where is not None and where <= offset):
                text = f"{'partly blocked' if status == PARTIAL else 'unconfirmed report'} on " \
                       f"{self.router.net.edges[i].name or 'an unnamed road'}: {why}".rstrip(": ")
                if text not in out:
                    out.append(text)
        return out

    def describe(self, path, offset, state):
        eta, low, high, metres = self.time_of(path, offset, state)
        total = sum(metres.values())
        return Plan(True, "route found", path=path, start_offset=offset, metres=total, eta_s=eta, eta_low_s=low,
                    eta_high_s=high, shares={k: v / total for k, v in sorted(metres.items())} if total else {},
                    turns=self.turns(path, offset), warnings=self.warnings_on(path, offset, state))

    def turns(self, path, offset=0.0):
        """Turn instructions with the metres from the start of the route."""
        words = {"uturn": "make a U-turn onto", "left": "turn left onto", "right": "turn right onto",
                 "continue": "continue onto"}
        return [(d, f"{words[action]} {road or 'unnamed road'}") for d, action, road in self.turn_list(path, offset)]

    def turn_list(self, path, offset=0.0):
        """(metres ahead, left / right / uturn / continue, road name) for each turn on a path."""
        net, out, travelled = self.router.net, [], -offset
        for a, b in zip(path, path[1:]):
            first, second = net.edges[a], net.edges[b]
            travelled += first.length
            change = (second.bearing(0) - first.bearing(first.length) + 180) % 360 - 180
            if turn(second.bearing(0), first.bearing(first.length)) > 150:
                out.append((round(travelled), "uturn", second.name))
            elif abs(change) > self.cfg["turns"]["angle_deg"]:
                out.append((round(travelled), "right" if change > 0 else "left", second.name))
            elif second.name and first.name != second.name:
                out.append((round(travelled), "continue", second.name))
        return out


class Trip:
    """One ambulance on its way. `version` goes up every time what the crew is told to drive changes."""

    def __init__(self, engine, origin_xy, goal_xy, auto_detour=True):
        """auto_detour False: an optional detour is only offered (self.offer) until accept() or reject()."""
        self.engine, self.version, self.gps_ok, self.offered = engine, 0, True, 0
        self.auto_detour, self.offer, self.offers, self.rejected = auto_detour, None, 0, []
        self.driven, self.offset, self.route, self.at = [], 0.0, None, 0  # at: place of the current edge in route
        self.origin, self.goal = engine.snap(origin_xy), engine.snap(goal_xy)
        if self.origin is None or self.goal is None:
            self.message = NOT_SUPPORTED
            return
        self._announce(engine.route(self.goal, origin=self.origin))

    def _announce(self, plan):
        """Called only with a finished result, so nothing half-made is ever shown."""
        self.version += 1
        self.offered, self.offer = 0, None
        self.route = plan if plan.ok and plan.path else None
        self.at = 0
        self.message = f"route version {self.version}" if self.route else plan.message

    def _on(self):
        """Where the ambulance is, for a new search."""
        if not self.driven:
            return None
        return self.driven[-1], self.offset, tuple(self.driven[:-1])

    def _replan(self, alternatives=True):
        return self.engine.route(self.goal, origin=self.origin, on=self._on(), alternatives=alternatives)

    def advance(self, metres):
        """Simulation: move along the current route. Returns False when there is no route to follow."""
        if not self.route:
            return False
        path = self.route.path
        if not self.driven:
            self.driven, self.offset = [path[0]], 0.0
        at = self.at
        length = lambda i: self.engine.router.net.edges[i].length
        self.offset += metres
        while self.offset > length(path[at]) and at + 1 < len(path):
            self.offset -= length(path[at])
            at += 1
            self.driven.append(path[at])
        self.offset = min(self.offset, length(path[at]))
        self.at = at
        return True

    def ahead(self):
        """(edges still to drive, metres already driven on the first one)."""
        if not self.route:
            return [], 0.0
        if not self.driven:
            return self.route.path, 0.0
        return self.route.path[self.at:], self.offset

    def update(self, update):
        """A road status message. Returns False if it was old or repeated."""
        if not self.engine.board.apply(update):
            return False
        self.check()
        return True

    def lose_gps(self):
        self.gps_ok = False

    def regain_gps(self, edge=None, offset=0.0):
        """GPS is back, optionally with the edge the vehicle is now known to be on."""
        self.gps_ok = True
        if edge is not None:
            if not self.driven or self.driven[-1] != edge:
                self.driven.append(edge)
            self.offset = offset
            if self.route:
                if edge not in self.route.path[self.at:]:
                    self._announce(self._replan())
                    return
                self.at = self.route.path.index(edge, self.at)
        if self.route is None and self.goal is not None and self.origin is not None:
            self._announce(self._replan())
        else:
            self.check()

    def check(self):
        """Look again at what lies ahead. A verified closure acts at once; anything optional must save enough,
        twice in a row."""
        if self.goal is None or self.origin is None:
            return
        state = self.engine.board.state()
        if self.route is None:
            if self.gps_ok:
                plan = self._replan()
                if plan.ok:
                    self._announce(plan)
            return
        path, offset = self.ahead()
        closed = {e for e, s in state.items() if s[0] == CLOSED}
        self.route.alternatives = [a for a in self.route.alternatives if not closed & set(a.path)]
        blocked = [i for n, i in enumerate(path) if state.get(i, (CLEAR,))[0] == CLOSED
                   and not (n == 0 and self.driven and state[i][1] is not None and state[i][1] <= offset)]
        if blocked:
            if not self.gps_ok:  # where the ambulance is now is unknown: withdraw rather than guess
                self._announce(type(self.route)(False, "position unknown and a closure is on the route: route "
                                                       "withdrawn until GPS returns"))
            else:
                self._announce(self._replan())
            return
        self.route.warnings = self.engine.warnings_on(path, offset, state)
        if not self.gps_ok:
            return
        best = self._replan(alternatives=False)  # only the best is compared; the rest is three times the work
        rules = self.engine.cfg["detour"]
        current = self.engine.time_of(path, offset, state)[0]
        saving = current - best.eta_s if best.ok else 0
        if best.ok and best.path != path and saving >= rules["min_saving_s"] \
                and not any(set(best.path[1:]) <= refused for refused in self.rejected):
            self.offered += 1
            if self.offered >= rules["updates"]:
                if self.auto_detour:
                    self._announce(self._replan())
                elif self.offer and set(best.path) <= set(self.offer["plan"].path):
                    self.offer.update(plan=best, saving_s=saving)
                else:
                    self.offers += 1
                    self.offer = {"id": self.offers, "plan": best, "saving_s": saving}
        else:
            self.offered, self.offer = 0, None

    def accept(self, offer_id):
        """Take an offered detour, worked out again from where the vehicle is now."""
        if not self.offer or self.offer["id"] != offer_id or not self.gps_ok:
            return False
        best = self._replan()
        if not best.ok:
            return False
        self._announce(best)
        return True

    def reject(self, offer_id):
        if not self.offer or self.offer["id"] != offer_id:
            return False
        self.rejected.append(set(self.offer["plan"].path))
        self.offer, self.offered = None, 0
        return True

    def locate(self, index, offset):
        """The vehicle is `offset` metres along route.path[index], at or beyond where it was."""
        if not self.driven:
            self.driven = [self.route.path[0]]
        self.driven += self.route.path[self.at + 1:index + 1]
        self.offset = offset if index > self.at else max(self.offset, offset)
        self.at = max(self.at, index)
