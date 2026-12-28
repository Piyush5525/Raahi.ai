"""Routing for Raahi.ai: A* on the directed road network, road status, and one active trip.

Plain Python. Positions are metres (the map's projection). Safety rules that everything here keeps:
a verified closure and a banned turn are never used; no route is announced until it exists; if no legal
route exists, that is what is said. Times are estimates from bus speeds and assumptions, NOT validated
for ambulances.
"""
import heapq
import itertools
import math
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from shapely.geometry import Point

from eta_network import turn

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "route.yaml").read_text(encoding="utf-8"))
ETA_LABEL = "estimate, not validated for ambulances"
CLOSED, PARTIAL, WARNING, CLEAR = "closed", "partial", "warning", "clear"
NO_ROUTE = "no legal route: do not proceed on guidance, use crew judgement or call control"
LOCKED_GATE = "no confirmed route: locked gate. " + NO_ROUTE
NOT_SUPPORTED = "not supported: outside the pilot area or too far from a mapped road"


@dataclass(frozen=True)
class Speed:
    kmh: float
    low_kmh: float
    high_kmh: float
    source: str  # a recent bus, b usual bus, c road-type median, d assumption, SIMULATED traffic
    age_s: float = None  # how old, for live sources
    weak: bool = False  # not to be relied on as much


@dataclass(frozen=True)
class Update:
    """One source's latest word about some directed road segments."""
    source_id: str
    seq: float  # larger is newer; an older or repeated one is ignored
    state: str  # closed, partial, warning, clear
    edges: tuple
    why: str = ""
    offsets: tuple = ()  # optional metres along each edge where the obstruction is


@dataclass(frozen=True)
class Gate:
    """A mapped gate. restricted: tagged private or no access, so only for trips that start or end behind it."""
    gate_id: str
    xy: tuple
    edges: tuple  # the directed edges that pass through it
    restricted: bool = False
    locked_tag: bool = False  # OpenStreetMap says locked=yes
    road: str = ""
    label: str = ""  # how people are told which gate


def lasting(rules, tau):
    """The chance a slowdown is still there when it is reached tau seconds from now. ASSUMPTION: slowdowns end at a
    steady rate (mean persist_s), and one within near_s is certainly still there."""
    persist = rules.get("persist_s") or 0
    if not persist or tau <= rules.get("near_s", 0):
        return 1.0
    return math.exp(-(tau - rules.get("near_s", 0)) / persist)


def needed(rules, problem):
    """Seconds another route must save. problem: (seconds until reached, age of the data, weak) of what is slow
    ahead, or None. More for far, old or weak data; less for near, fresh and confirmed."""
    base = rules["min_saving_s"]
    if problem is None:
        return base
    tau, age, weak = problem
    if tau <= rules.get("near_s", 0) and not weak and (age or 0) <= 300:
        out = base * rules.get("near_factor", 1.0)
    else:
        out = base * (1 + rules.get("far_weight", 0) * (1 - lasting(rules, tau))
                      + rules.get("age_weight", 0) * min((age or 0) / 900, 1) + rules.get("weak_weight", 0) * weak)
    return max(out, min(base, rules.get("floor_s", 0)))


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
    gates: list = field(default_factory=list)  # ids of gates still ahead that nobody has marked open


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
        self.turn_s = None  # (seconds for a turn, for a U-turn), or None: turns take no time (see `turns` in the settings)
        self._ends = None
        self.same = {}  # node -> the nodes that count as the same place: both sides of the road in front of a hospital

    def turning(self, a, b):
        """Seconds that the turn from one road into the next takes: slowing down, looking, going on."""
        if self.turn_s is None:
            return 0.0
        if self._ends is None:
            self._ends = [(e.bearing(min(12, e.length)), e.bearing(max(e.length - 12, 0))) for e in self.net.edges]
        angle = turn(self._ends[b][0], self._ends[a][1])
        return self.turn_s[1] if angle > 150 else self.turn_s[0] if angle > 50 else 0.0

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
        if not memory:  # the usual case, without building and slicing a sequence
            pair = (edge, nxt)
            if pair in self.banned:
                return None
            return pair if pair in self.prefixes else (nxt,) if (nxt,) in self.prefixes else ()
        sequence = (memory or (edge,)) + (nxt,)
        if any(sequence[k:] in self.banned for k in range(len(sequence) - 1)):
            return None
        return self.state_after(sequence)

    def search(self, starts, goal, costs, use_heuristic=True):
        """starts: [(cost so far, edge, memory)] with the edge already counted. Returns (cost, edges) or None.
        costs: edge -> seconds, or missing when the edge must not be used."""
        gx, gy = self.node_xy[goal]
        goals = self.same.get(goal, (goal,))
        apart = max(math.dist(self.node_xy[g], (gx, gy)) for g in goals)

        def bound(i):  # never more than the real remaining time: straight line at the fastest speed anywhere
            if not use_heuristic:
                return 0.0
            x, y = self.tail[i]
            return max(0.0, math.hypot(x - gx, y - gy) - apart) / self.vmax

        best, parent, queue = {}, {}, []
        for cost, edge, memory in starts:
            state = (edge, memory)
            best[state], parent[state] = cost, None
            heapq.heappush(queue, (cost + bound(edge), cost, edge, memory))
        while queue:
            _, cost, edge, memory = heapq.heappop(queue)
            if cost > best[edge, memory]:
                continue
            if self.net.edges[edge].v in goals:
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
                state, new = (nxt, remember), cost + costs[nxt] + (self.turning(edge, nxt) if self.turn_s else 0.0)
                if new < best.get(state, math.inf):
                    best[state], parent[state] = new, (edge, memory)
                    heapq.heappush(queue, (new + bound(nxt), new, nxt, remember))
        return None


class Engine:
    def __init__(self, router, centre=(0.0, 0.0), radius_m=1e9, cfg=CFG):
        self.router, self.centre, self.radius, self.cfg = router, centre, radius_m, cfg
        self.board = Board()
        self.normal = None  # one Speed per edge without anything live, when the caller knows it
        self.reach = None  # edge -> seconds from the ambulance, while a route is being judged
        self.places = self._main_nodes()
        self.place_xy = np.array([router.node_xy[n] for n in self.places])
        self.marks = {}  # gate id -> "open" or "locked", as an operator said
        self.delays = {}  # report id -> {"edges": {edge: offset}, "seconds", "sure", "type"}: an ASSUMED delay
        self.live = set()  # edges whose speed is measured or SIMULATED now
        self.believed = frozenset()  # unconfirmed reports whose delay counts in this search
        self.slow = set()  # edges clearly slower than normal now
        self.roundabouts = set()  # edges that are part of a roundabout
        self._timed = [], {}  # (one Speed per edge, seconds per usable edge at those speeds): working all out again is half the time of a route
        self._calm = None, None  # (normal speeds, node -> [(next node, seconds)]) for `looking`
        self.fronts = []  # (where a hospital is, the node on the road of its published address)
        self.set_gates(())

    # ---- delays -------------------------------------------------------------

    @contextmanager
    def believing(self, reports):
        before, self.believed = self.believed, frozenset(reports)
        try:
            yield
        finally:
            self.believed = before

    def delayed(self, edge, offset=0.0):
        """[(report id, seconds)] still ahead on an edge, of the delays that count. Never reduced for distance:
        how long accidents and other reports last is not known; the tuning was on traffic jams only."""
        return [(name, d["seconds"]) for name, d in self.delays.items()
                if edge in d["edges"] and (d["sure"] or name in self.believed)
                and not (offset > 0 and d["edges"][edge] <= offset)]

    @contextmanager
    def looking(self, origin=None, on=None):
        """Judge roads as seen from here: what is far off counts less. on: (edge, metres along it, ...)."""
        if self.reach is not None or not (self.cfg["reroute"].get("persist_s") and self.normal):
            yield
            return
        net, length = self.router.net, lambda i: self.router.net.edges[i].length
        if self._calm[0] != self.normal:  # quick when nothing changed: the same objects
            ways = {}
            for i, e in enumerate(net.edges):
                ways.setdefault(e.u, []).append((e.v, e.length / (self.normal[i].kmh / 3.6)))
            self._calm = list(self.normal), ways
        ways, count = self._calm[1], itertools.count()
        plain = lambda i: length(i) / (self.normal[i].kmh / 3.6)
        start, already = origin, 0.0
        if on is not None:
            start, already = net.edges[on[0]].v, plain(on[0]) * max(length(on[0]) - on[1], 0.0) / length(on[0])
        best, queue = {start: already}, [(already, 0, start)]
        while queue:
            d, _, node = heapq.heappop(queue)
            if d > best[node]:
                continue
            for there, seconds in ways.get(node, ()):
                new = d + seconds
                if new < best.get(there, math.inf):
                    best[there] = new
                    heapq.heappush(queue, (new, next(count), there))
        self.reach = {i: best[e.u] for i, e in enumerate(net.edges) if e.u in best}
        if on is not None:
            self.reach[on[0]] = 0.0
        try:
            yield
        finally:
            self.reach = None

    def still_there(self, edge):
        return 1.0 if self.reach is None else lasting(self.cfg["reroute"], self.reach.get(edge, 0.0))

    def edge_seconds(self, i, factor=1.0, speed="kmh"):
        """Seconds to drive an edge. A live speed far off is weighed against the normal one."""
        length = self.router.net.edges[i].length
        out = length / (getattr(self.router.speeds[i], speed) * factor / 3.6)
        if self.reach is not None and i in self.live:
            p = self.still_there(i)
            out = p * out + (1 - p) * length / (getattr(self.normal[i], speed) * factor / 3.6)
        return out

    def factor(self, edge, status):
        """A partly blocked road is slowed by assumption, unless its speed is known now."""
        return self.cfg["status"]["partial_speed_factor"] if status == PARTIAL and edge not in self.live else 1.0

    # ---- gates -------------------------------------------------------------

    def set_gates(self, gates):
        self.gates = {g.gate_id: g for g in gates}
        self.gates_on = {}  # edge -> gates it passes
        for g in gates:
            for i in g.edges:
                self.gates_on.setdefault(i, []).append(g)
        self._enclosed = {}

    def _behind(self, restricted_only):
        """node -> gates, for places that cannot be both reached and left without passing one of them."""
        if restricted_only not in self._enclosed:
            import networkx as nx

            chosen = [g for g in self.gates.values() if g.restricted or not restricted_only]
            barred = {i for g in chosen for i in g.edges}
            net, unusable = self.router.net, self.router.unusable
            whole = nx.DiGraph((e.u, e.v) for i, e in enumerate(net.edges) if i not in unusable)
            rest = nx.DiGraph((e.u, e.v) for i, e in enumerate(net.edges) if i not in unusable and i not in barred)
            main = max(nx.strongly_connected_components(rest), key=len) if len(rest) else set()
            out = {}
            for area in nx.weakly_connected_components(whole.subgraph(set(whole) - main)):
                bordering = {g.gate_id for g in chosen
                             if any(net.edges[i].u in area or net.edges[i].v in area for i in g.edges)}
                out.update({node: bordering for node in area})
            self._enclosed[restricted_only] = out
        return self._enclosed[restricted_only]

    def locked(self, gate_id):
        """An operator said so, or OpenStreetMap does and no operator has marked it open."""
        mark = self.marks.get(gate_id)
        return mark == "locked" or (mark != "open" and self.gates[gate_id].locked_tag)

    def _closed_gates(self, ends):
        """(gates that must not be passed, gates better avoided) for a trip between these nodes."""
        inside = lambda behind: set().union(*(behind.get(n, set()) for n in ends))
        private_ok, plain_ok = inside(self._behind(True)), inside(self._behind(False))
        barred, avoid = set(), set()
        for gate_id, g in self.gates.items():
            mark = self.marks.get(gate_id)
            if self.locked(gate_id) or (mark != "open" and g.restricted and gate_id not in private_ok):
                barred.add(gate_id)
            elif mark != "open" and gate_id not in plain_ok:
                avoid.add(gate_id)
        return barred, avoid

    def gates_ahead(self, path, offset=0.0):
        """Gates still to be passed on a path, in driving order."""
        out = []
        for n, i in enumerate(path):
            for g in self.gates_on.get(i, ()):
                passed = n == 0 and offset > 0 and self.router.net.edges[i].line.project(Point(g.xy)) <= offset
                if not passed and g.gate_id not in out:
                    out.append(g.gate_id)
        return out

    def blocked(self, path, offset, state, ends, driving):
        """True if what lies ahead on a path may not be driven: a verified closure or a gate."""
        barred = self._closed_gates(ends)[0]
        for n, i in enumerate(path):
            status, where, _ = state.get(i, (CLEAR, None, ""))
            if status == CLOSED and not (n == 0 and driving and where is not None and where <= offset):
                return True
        return bool(barred & set(self.gates_ahead(path, offset)))

    def _main_nodes(self):
        """Nodes of the largest part of the map where every place can reach every other (ignoring closures)."""
        import networkx as nx

        graph = nx.DiGraph((e.u, e.v) for i, e in enumerate(self.router.net.edges) if i not in self.router.unusable)
        return sorted(max(nx.strongly_connected_components(graph), key=len), key=str)

    def snap(self, xy):
        """The road node a place is taken to be at, or None if it is not supported."""
        if math.dist(xy, self.centre) > self.radius:
            return None
        for at, node in self.fronts:
            if math.dist(xy, at) < 1:
                return node
        distance = np.hypot(*(self.place_xy - xy).T)
        n = int(distance.argmin())
        return self.places[n] if distance[n] <= self.cfg["places"]["snap_m"] else None

    def front(self, xy, road):
        """The place at xy has its address on this road: ways to it start and end there, on either side, and not in the street that
        happens to be nearest. This says nothing about where an entrance is. False if the road is too far away."""
        net, main = self.router.net, set(self.places)
        near = sorted((math.dist(xy, self.router.node_xy[n]), str(n), n) for n in {n for e in net.edges if e.name == road for n in (e.u, e.v)} & main)
        if not near or near[0][0] > self.cfg["places"]["snap_m"]:
            return False
        node = near[0][2]
        both = [n for d, _, n in near if d <= near[0][0] + 60 and math.dist(self.router.node_xy[n], self.router.node_xy[node]) <= 80]
        self.router.same[node] = tuple(both)
        self.fronts.append((tuple(xy), node))
        return True

    def costs(self, state=None):
        """Seconds per usable edge under the current road status. Verified closures are simply absent."""
        state = self.board.state() if state is None else state
        speeds, unusable, (known, seconds) = self.router.speeds, self.router.unusable, self._timed
        if known != speeds:  # quick when nothing changed: the same objects. Else only the roads with another speed
            fresh = len(known) != len(speeds)
            for i, speed in enumerate(speeds):
                if i not in unusable and (fresh or speed is not known[i]):
                    seconds[i] = self.router.net.edges[i].length / (speed.kmh / 3.6)
            self._timed = list(speeds), seconds
        out = dict(seconds)
        for i in {*state, *(self.live if self.reach is not None else ())}:  # closed, partly blocked, or live and perhaps far off
            if i in out:
                status = state.get(i, (CLEAR,))[0]
                if status == CLOSED:
                    del out[i]
                else:
                    out[i] = self.edge_seconds(i, self.factor(i, status))
        for d in self.delays.values():
            for i in d["edges"]:
                if i in out:
                    out[i] += max((s for _, s in self.delayed(i)), default=0)
        return out

    def _starts(self, origin, on, costs, state, barred=frozenset()):
        """Where the search begins: at a node, or part way along the edge being driven."""
        if on is None:
            return [(costs[i], i, self.router.state_after((i,))) for n in self.router.same.get(origin, (origin,))
                    for i in self.router.net.out.get(n, ()) if i in costs]
        edge, offset, history = on
        status, where, _ = state.get(edge, (CLEAR, None, ""))
        if status == CLOSED and (where is None or where > offset):
            return []  # the closure is ahead on this very road, and there is no legal way off before it
        if barred & set(self.gates_ahead([edge], offset)):
            return []  # a gate that may not be passed is ahead on this very road
        length = self.router.net.edges[edge].length
        rest = self.edge_seconds(edge, self.factor(edge, status)) * max(length - offset, 0.0) / length
        rest += max((s for _, s in self.delayed(edge, offset)), default=0)
        return [(rest, edge, self.router.state_after((*history, edge)))]

    def route(self, goal, origin=None, on=None, alternatives=True, use_heuristic=True):
        """goal, origin: road nodes. on: (edge, metres along it, edges driven before it) for a moving vehicle.
        A gate nobody has marked open is avoided when that costs no more than gates.max_added_s."""
        with self.looking(origin, on):
            return self._route(goal, origin, on, alternatives, use_heuristic)

    def _route(self, goal, origin, on, alternatives, use_heuristic):
        if on is None and origin == goal:
            return Plan(True, "already there", shares={})
        state = self.board.state()
        barred, avoid = self._closed_gates([n for n in (origin, goal) if n is not None])
        offset = on[1] if on else 0.0
        costs = self._without(self.costs(state), barred)
        starts = self._starts(origin, on, costs, state, barred)
        found = self.router.search(starts, goal, costs, use_heuristic) if starts else None
        if found is None:
            blocking = self._locked_in_the_way(goal, origin, on, state, barred)
            return Plan(False, LOCKED_GATE, gates=blocking) if blocking else Plan(False, NO_ROUTE)
        here = set(self.gates_ahead([on[0]], offset)) if on else set()  # on this road: cannot be avoided
        passes, tried = set(self.gates_ahead(found[1], offset)), None
        unmarked = {g for g in self.gates if self.marks.get(g) != "open"} - barred
        for shun in (unmarked - here, avoid - here):  # first no gate at all, else none that could be left out
            if not passes & shun or shun == tried:
                continue
            tried = shun
            free = self._without(costs, shun)
            free_starts = self._starts(origin, on, free, state, barred)
            other = self.router.search(free_starts, goal, free, use_heuristic) if free_starts else None
            if other and not shun & set(self.gates_ahead(other[1], offset)) \
                    and other[0] - found[0] <= self.cfg["gates"]["max_added_s"]:
                found, costs, starts = other, free, free_starts
                break
        plan = self.describe(found[1], offset, state)
        if alternatives:
            plan.alternatives = self._alternatives(starts, goal, costs, state, plan)
        return plan

    def _without(self, costs, gates):
        """The same without the roads that pass one of these gates."""
        shut = {i for i, on in self.gates_on.items() if any(g.gate_id in gates for g in on)}
        return {i: c for i, c in costs.items() if i not in shut}

    def _locked_in_the_way(self, goal, origin, on, state, barred):
        """The locked gates a route would have to pass, as few as possible; none if locks are not what stops it."""
        locked = {g for g in barred if self.locked(g)}
        if not locked:
            return []
        others = barred - locked
        costs = {i: c + 1e6 * any(g.gate_id in locked for g in self.gates_on.get(i, ()))
                 for i, c in self.costs(state).items()
                 if not any(g.gate_id in others for g in self.gates_on.get(i, ()))}
        starts = self._starts(origin, on, costs, state, others)
        found = self.router.search(starts, goal, costs) if starts else None
        return [g for g in self.gates_ahead(found[1], on[1] if on else 0.0) if g in locked] if found else []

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
        metres, delays = {}, {}
        for n, i in enumerate(path):
            length = self.router.net.edges[i].length - (offset if n == 0 else 0.0)
            speed = self.router.speeds[i]
            f = self.factor(i, state.get(i, (CLEAR,))[0])
            delays.update(self.delayed(i, offset if n == 0 else 0.0))  # each report once
            whole = self.router.net.edges[i].length
            eta += self.edge_seconds(i, f) * length / whole
            low += self.edge_seconds(i, f, "high_kmh") * length / whole
            high += self.edge_seconds(i, f, "low_kmh") * length / whole
            metres[speed.source] = metres.get(speed.source, 0.0) + length
        extra = sum(delays.values()) + sum(self.router.turning(a, b) for a, b in zip(path, path[1:]))
        return eta + extra, low + extra, high + extra, metres

    def warnings_on(self, path, offset, state):
        out = []
        for n, i in enumerate(path):
            note = self.router.notes.get(i)
            if note and note not in out:
                out.append(note)
            status, where, why = state.get(i, (CLEAR, None, ""))
            for gate_id in self.gates_ahead([i], offset if n == 0 else 0.0):
                if self.marks.get(gate_id) != "open":
                    text = self.gate_warning(self.gates[gate_id])
                    if text not in out:
                        out.append(text)
            if status in (WARNING, PARTIAL) and not (n == 0 and where is not None and where <= offset):
                text = f"{'partly blocked' if status == PARTIAL else 'unconfirmed report'} on " \
                       f"{self.router.net.edges[i].name or 'an unnamed road'}: {why}".rstrip(": ")
                if text not in out:
                    out.append(text)
            for name, seconds in self.delayed(i, offset if n == 0 else 0.0):
                text = f"assumed delay of {round(seconds / 60)} min for a reported {self.delays[name]['type']}"
                if text not in out:
                    out.append(text)
        return out

    def gate_warning(self, g):
        kind = "a gate tagged private or no access" if g.restricted else "a mapped gate"
        return f"passes {kind} on {g.road or 'an unnamed road'} (may be locked)"

    def describe(self, path, offset, state):
        eta, low, high, metres = self.time_of(path, offset, state)
        total = sum(metres.values())
        return Plan(True, "route found", path=path, start_offset=offset, metres=total, eta_s=eta, eta_low_s=low,
                    eta_high_s=high, shares={k: v / total for k, v in sorted(metres.items())} if total else {},
                    turns=self.turns(path, offset), warnings=self.warnings_on(path, offset, state),
                    gates=[g for g in self.gates_ahead(path, offset) if self.marks.get(g) != "open"])

    def turns(self, path, offset=0.0):
        """Turn instructions with the metres from the start of the route."""
        words = {"uturn": "make a U-turn onto", "left": "turn left onto", "right": "turn right onto",
                 "continue": "continue onto"}
        return [(d, f"{words.get(action) or 'at the roundabout, take the exit onto'} {road or 'unnamed road'}")
                for d, action, road in self.turn_list(path, offset)]

    def turn_list(self, path, offset=0.0):
        """(metres ahead, left / right / uturn / continue, road name) for each turn on a path."""
        net, out, travelled = self.router.net, [], -offset
        for n, (a, b) in enumerate(zip(path, path[1:])):
            first, second = net.edges[a], net.edges[b]
            travelled += first.length
            if b in self.roundabouts:  # one instruction, given where the roundabout is entered
                if a not in self.roundabouts or n == 0:
                    out += self._roundabout(path, n if a in self.roundabouts else n + 1, round(travelled))
                continue
            if a in self.roundabouts:
                continue
            change = (second.bearing(0) - first.bearing(first.length) + 180) % 360 - 180
            if turn(second.bearing(0), first.bearing(first.length)) > 150:
                out.append((round(travelled), "uturn", second.name))
            elif abs(change) > self.cfg["turns"]["angle_deg"]:
                out.append((round(travelled), "right" if change > 0 else "left", second.name))
            elif second.name and first.name != second.name:
                out.append((round(travelled), "continue", second.name))
        return out

    def _roundabout(self, path, start, metres):
        """[(metres, "roundabout:side:exit number", road)] for the ring entered at path[start]. The number is
        left empty when it cannot be counted: already on the ring, or a ring not whole in this map."""
        net = self.router.net
        leave = next((n for n in range(start, len(path)) if path[n] not in self.roundabouts), None)
        if leave is None:
            return []
        out_of = net.edges[path[leave]]
        entered = net.edges[path[start - 1]] if start and path[start - 1] not in self.roundabouts else None
        before = entered or net.edges[path[start]]
        angle = (out_of.bearing(min(20, out_of.length)) - before.bearing(max(before.length - 20, 0)) + 180) % 360 - 180
        side = "straight" if abs(angle) <= self.cfg["turns"]["angle_deg"] else "right" if angle > 0 else "left"
        number = ""
        if entered is not None and self._whole_ring(net.edges[path[start]].u):
            exits = {net.edges[i].u for i in path[start + 1:leave + 1]
                     if any(j not in self.roundabouts and j not in self.router.unusable
                            for j in net.out.get(net.edges[i].u, ()))}
            number = str(len(exits)) if exits else ""
        return [(metres, f"roundabout:{side}:{number}", out_of.name)]

    def _whole_ring(self, node):
        """True if the roundabout edges lead from this node back to it."""
        net, seen, todo = self.router.net, set(), [node]
        while todo:
            for i in net.out.get(todo.pop(), ()):
                if i in self.roundabouts:
                    end = net.edges[i].v
                    if end == node:
                        return True
                    if end not in seen:
                        seen.add(end)
                        todo.append(end)
        return False


class Trip:
    """One ambulance on its way. `version` goes up every time what the crew is told to drive changes."""

    def __init__(self, engine, origin_xy, goal_xy):
        """self.offer: a faster route because of an unconfirmed report, until accept() or reject()."""
        self.engine, self.version, self.gps_ok, self.offered = engine, 0, True, 0
        self.offer, self.offers, self.rejected = None, 0, []
        self.driven, self.offset, self.route, self.at = [], 0.0, None, 0  # at: place of the current edge in route
        self.held, self.message = False, ""  # held: no route until the vehicle is placed on a road again
        # expired: GPS lost too long to plan from the last known position. from_last_known: this route was
        # planned from it
        self.expired, self.from_last_known = True, False
        self._reset_decisions()
        self.locked_by = []  # gate ids, when a locked gate is why there is no route
        self.origin, self.goal = engine.snap(origin_xy), engine.snap(goal_xy)
        if self.origin is None or self.goal is None:
            self.message = NOT_SUPPORTED
            return
        self._announce(engine.route(self.goal, origin=self.origin))

    def _reset_decisions(self):
        self.believed = set()  # unconfirmed reports the driver chose to act on
        self.now, self.changed_at = None, None  # seconds, when the caller keeps time
        self.previous = None  # edges of the route before the last change made for time
        self.decision, self.decisions = None, 0
        self.switch = None  # the decision that made the present route; later ones must not hide it

    def decide(self, kind, **details):
        """Why the route changed, or did not. Kept until the next one."""
        self.decisions += 1
        self.decision = {"id": self.decisions, "kind": kind, "version": self.version, **details}
        if kind in ("switched", "kept"):
            self.switch = self.decision

    def _announce(self, plan):
        """Called only with a finished result, so nothing half-made is ever shown."""
        self.version += 1
        if self.version > 1:
            self.changed_at = self.now
        self.previous = None
        self.offered, self.offer = 0, None
        self.from_last_known = False
        self.route = plan if plan.ok and plan.path else None
        self.locked_by = [] if plan.ok else list(plan.gates)
        self.at = 0
        self.message = f"route version {self.version}" if self.route else plan.message

    def hold(self, message):
        """Take the route away and keep it away until place(): where to plan from is not known."""
        self._announce(Plan(False, message))
        self.held = True

    def place(self, edge, offset):
        """The vehicle is known to be here, heading along this edge: plan from there."""
        self.driven, self.offset, self.held = [edge], offset, False
        self._announce(self._replan())

    def snapshot(self):
        """Everything needed to carry on after a restart, as plain JSON types."""
        kept = lambda plan: None if plan is None else {"path": plan.path, "offset": plan.start_offset}
        return {**{k: getattr(self, k) for k in ("version", "gps_ok", "offered", "offers", "driven",
                                                 "offset", "at", "origin", "goal", "message", "held", "locked_by",
                                                 "expired", "from_last_known", "changed_at", "previous",
                                                 "decision", "decisions", "switch")},
                "believed": sorted(self.believed),
                "rejected": [sorted(r) for r in self.rejected], "route": kept(self.route),
                "offer": None if not self.offer else {**{k: v for k, v in self.offer.items() if k != "plan"},
                                                      **kept(self.offer["plan"])}}

    @classmethod
    def restore(cls, engine, data):
        """A trip as it was. Call check() before giving any guidance from it."""
        trip = cls.__new__(cls)
        trip.engine = engine
        for k in ("version", "gps_ok", "offered", "offers", "driven", "offset", "at", "origin",
                  "goal", "message", "held"):
            setattr(trip, k, data[k])
        trip.locked_by = data.get("locked_by", [])
        trip.expired, trip.from_last_known = data.get("expired", True), data.get("from_last_known", False)
        trip.rejected = [set(r) for r in data["rejected"]]
        trip._reset_decisions()
        for k in ("changed_at", "previous", "decision", "decisions", "switch"):
            setattr(trip, k, data.get(k, getattr(trip, k)))
        trip.believed = set(data.get("believed", []))
        state = engine.board.state()
        def again(kept):
            with trip._looking():
                return engine.describe(kept["path"], kept["offset"], state)

        trip.route = again(data["route"]) if data["route"] else None
        trip.offer = None if not data["offer"] else {
            **{k: v for k, v in data["offer"].items() if k not in ("path", "offset")}, "plan": again(data["offer"])}
        return trip

    def gates_to_pass(self):
        """Gates still ahead of the vehicle that nobody has marked open."""
        path, offset = self.ahead()
        return [g for g in self.engine.gates_ahead(path, offset) if self.engine.marks.get(g) != "open"]

    def _looking(self):
        return self.engine.looking(self.origin, self._on())

    def _on(self):
        """Where the ambulance is, for a new search."""
        if not self.driven:
            return None
        return self.driven[-1], self.offset, tuple(self.driven[:-1])

    def _committed(self):
        """The edges ahead that cannot be changed: the one being driven, and the next if its turn is this close."""
        path, offset = self.ahead()
        if not path or not self.driven or path[0] != self.driven[-1]:
            return []
        length = lambda i: self.engine.router.net.edges[i].length
        out, metres = [path[0]], length(path[0]) - offset
        while metres < self.engine.cfg["reroute"]["turn_guard_m"] and len(out) < len(path):
            out.append(path[len(out)])
            metres += length(out[-1])
        return out

    def _replan(self, alternatives=True):
        with self.engine.believing(self.believed):
            keep = self._committed()
            if len(keep) > 1:
                last = keep[-1]
                on = (last, self.engine.router.net.edges[last].length, (*self.driven[:-1], *keep[:-1]))
                plan = self.engine.route(self.goal, origin=self.origin, on=on, alternatives=False)
                state = self.engine.board.state()
                if plan.ok and not self.engine.blocked(keep, self.offset, state, [self.origin, self.goal], True):
                    return self.engine.describe([*keep[:-1], *plan.path], self.offset, state)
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

    def lose_gps(self, keep=False):
        """keep: plan from the last known position if the road closes, until expire_gps() is called."""
        if self.gps_ok:
            self.expired = not keep
        self.gps_ok = False

    def expire_gps(self):
        """Lost too long: a route that was planned from the last known position is taken away."""
        self.expired = True
        if self.from_last_known and self.route:
            self._announce(Plan(False, "GPS lost too long: the route from the last known position is withdrawn"))

    def regain_gps(self, edge=None, offset=0.0):
        """GPS is back, optionally with the edge the vehicle is now known to be on."""
        guessed, self.gps_ok = self.from_last_known, True
        if self.held:
            return
        if edge is not None:
            if not self.driven or self.driven[-1] != edge:
                self.driven.append(edge)
            self.offset = offset
            if self.route:
                if edge not in self.route.path[self.at:]:
                    self._announce(self._replan())
                    return
                self.at = self.route.path.index(edge, self.at)
        if (guessed or self.route is None) and self.goal is not None and self.origin is not None:
            self._announce(self._replan())
        else:
            self.check()

    def check(self, now=None):
        """Look again at what lies ahead. A verified closure acts at once; a change made for time must save
        enough on two checks in a row, and not too soon after the last change. now: seconds."""
        self.now = now
        if self.goal is None or self.origin is None or self.held:
            return
        with self._looking():
            self._check()

    def _check(self):
        state = self.engine.board.state()
        if self.route is None:
            if self.gps_ok:
                plan = self._replan()
                if plan.ok or plan.gates != self.locked_by:  # a way has opened, or the reason for none has changed
                    self._announce(plan)
            return
        path, offset = self.ahead()
        closed = {e for e, s in state.items() if s[0] == CLOSED}
        self.route.alternatives = [a for a in self.route.alternatives if not closed & set(a.path)]
        if self.engine.blocked(path, offset, state, [self.origin, self.goal], bool(self.driven)):
            if not self.gps_ok and self.expired:  # where the ambulance is now is unknown: withdraw rather than guess
                self._announce(type(self.route)(False, "position unknown and the route ahead is blocked: route "
                                                       "withdrawn until GPS returns"))
            else:
                self._announce(self._replan())
                self.from_last_known = not self.gps_ok and self.route is not None
            return
        with self.engine.believing(self.believed):
            self.route.warnings = self.engine.warnings_on(path, offset, state)
        if not self.gps_ok:
            return
        self._offer_for_reports(path, offset, state)
        self._compare(path, offset, state)

    def _times(self, path, offset, state, believed):
        """(time left on this route, the best other plan) if these reports are taken as true."""
        kept, self.believed = self.believed, set(believed)
        try:
            best = self._replan(alternatives=False)  # only the best is compared; the rest is three times the work
            with self.engine.believing(self.believed):
                return self.engine.time_of(path, offset, state)[0], best
        finally:
            self.believed = kept

    def _problem(self, path, offset):
        """(seconds until reached, age of the data, weak) of the first thing slowing the road ahead, or None."""
        engine = self.engine
        for n, i in enumerate(path):
            found = engine.delayed(i, offset if n == 0 else 0.0)
            if found:  # a report is weighed for how sure it is, not for how far away it is
                return 0.0, 0, engine.delays[found[0][0]].get("weak", False)
            if i in engine.slow:
                speed = engine.router.speeds[i]
                return (engine.reach or {}).get(i, 0.0), speed.age_s, speed.weak
        return None

    def _worth(self, path, offset, current, best, offer=False):
        """True if another route saves enough and was not already refused. An offer is the driver's choice, so it
        needs only the plain saving; the weighting is for changes made without asking."""
        with self.engine.believing(self.believed):
            problem = None if offer else self._problem(path, offset)
            enough = needed(self.engine.cfg["reroute"], problem)
        return best.ok and best.path != path and current - best.eta_s >= enough - 0.5 \
            and not any(set(best.path[1:]) <= refused for refused in self.rejected)

    def _slow_ahead(self, path, offset):
        """(cause, road) of what delays the road ahead, or None."""
        with self.engine.believing(self.believed):
            for n, i in enumerate(path):
                found = self.engine.delayed(i, offset if n == 0 else 0.0)
                if found:
                    return self.engine.delays[found[0][0]]["type"], self.engine.router.net.edges[i].name
        for i in path:
            if i in self.engine.slow:
                return "traffic", self.engine.router.net.edges[i].name
        return None

    def _compare(self, path, offset, state):
        rules = self.engine.cfg["reroute"]
        current, best = self._times(path, offset, state, self.believed)
        cause = self._slow_ahead(path, offset)
        if not self._worth(path, offset, current, best):
            self.offered = 0
            if cause and not (self.decision and self.decision["kind"] in ("fastest", "switched", "kept")
                              and self.decision["version"] == self.version and self.decision["road"] == cause[1]):
                self.decide("fastest", cause=cause[0], road=cause[1], old_s=round(current), new_s=round(current))
            return
        self.offered += 1
        waiting = self.now is not None and self.changed_at is not None and self.now - self.changed_at < rules["wait_s"]
        if self.offered < rules["checks"] or waiting:
            return
        # why it is faster: what is slow on the route being left, else a road that has become clear
        self._switch(path, current, *(cause or ("faster", "")))

    def _switch(self, old, current, cause, road):
        plan = self._replan()
        if not plan.ok:
            return False
        self._announce(plan)
        self.previous = list(old)
        self.decide("switched", cause=cause, road=road, old_s=round(current), new_s=round(plan.eta_s),
                    saving_s=round(current - plan.eta_s))
        return True

    def _offer_for_reports(self, path, offset, state):
        """An unconfirmed report ahead: not acted on, but the faster way is offered."""
        ahead = {name for n, i in enumerate(path) for name, d in self.engine.delays.items()
                 if not d["sure"] and name not in self.believed and i in d["edges"]
                 and not (n == 0 and d["edges"][i] <= offset)}
        if ahead:
            current, best = self._times(path, offset, state, self.believed | ahead)
            if self._worth(path, offset, current, best, offer=True):
                first = self.engine.delays[sorted(ahead)[0]]
                if not self.offer or self.offer["believe"] != sorted(ahead):
                    self.offers += 1
                    self.offer = {"id": self.offers}
                self.offer.update(plan=best, saving_s=current - best.eta_s, believe=sorted(ahead),
                                  cause=first["type"], old_s=round(current), new_s=round(best.eta_s))
                return
        self.offer = None

    def accept(self, offer_id):
        """Take an offered route, worked out again from where the vehicle is now."""
        with self._looking():
            return self._accept(offer_id)

    def _accept(self, offer_id):
        if not self.offer or self.offer["id"] != offer_id or not self.gps_ok or not self.route:
            return False
        offer, state = self.offer, self.engine.board.state()
        old, offset = self.ahead()
        before = set(self.believed)
        self.believed |= set(offer.get("believe", ()))
        with self.engine.believing(self.believed):
            current = self.engine.time_of(old, offset, state)[0]
        road = self._slow_ahead(old, offset)
        if not self._switch(old, current, offer.get("cause", "faster"), road[1] if road else ""):
            self.believed = before
            return False
        return True

    def reject(self, offer_id):
        if not self.offer or self.offer["id"] != offer_id:
            return False
        self.rejected.append(set(self.offer["plan"].path))
        self.offer, self.offered = None, 0
        return True

    def can_keep_old(self):
        """The route before the last change can still be driven from here."""
        if not (self.previous and self.route and self.gps_ok and self.driven and self.driven[-1] in self.previous):
            return False
        rest = self.previous[self.previous.index(self.driven[-1]):]
        return not self.engine.blocked(rest, self.offset, self.engine.board.state(), [self.origin, self.goal], True)

    def keep_old(self, now=None):
        with self._looking():
            return self._keep_old(now)

    def _keep_old(self, now):
        if not self.can_keep_old():
            return False
        self.now = now
        rest = self.previous[self.previous.index(self.driven[-1]):]
        left, road = self.route.path[self.at:], self.decision.get("road", "") if self.decision else ""
        state = self.engine.board.state()
        with self.engine.believing(self.believed):
            current = self.engine.time_of(left, self.offset, state)[0]
            plan = self.engine.describe(rest, self.offset, state)
        self.rejected.append(set(left))
        self._announce(plan)
        self.decide("kept", cause="driver", road=road, old_s=round(current), new_s=round(plan.eta_s))
        return True

    def locate(self, index, offset):
        """The vehicle is `offset` metres along route.path[index], at or beyond where it was."""
        if not self.driven:
            self.driven = [self.route.path[0]]
        self.driven += self.route.path[self.at + 1:index + 1]
        self.offset = offset if index > self.at else max(self.offset, offset)
        self.at = max(self.at, index)
