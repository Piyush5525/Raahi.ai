"""500 random trips on the real pilot map: A* against Dijkstra, calculation time, speed sources, safety checks.

    python backend/src/route_bench.py     # -> backend/results/route/bench_report.md
"""
import random
import time

from dataclasses import replace

import numpy as np

from route_engine import CLOSED, Update
from route_map import OUT, PilotMap

TRIPS = 500


def breaks_a_rule(router, path):
    if any(i in router.unusable for i in path):
        return True
    if any(tuple(path[k:k + len(b)]) == b for b in router.banned for k in range(len(path) - len(b) + 1)):
        return True
    return any((a := router.net.edges[p]).u == (b := router.net.edges[q]).v and a.v == b.u
               and a.v not in router.dead_ends for p, q in zip(path, path[1:]))


def gate_section(pilot, engine, pairs):
    """The same trips with gates treated as before (open road) and by the gate rules."""
    through = lambda plan: {g.gate_id for g in pilot.gate_list if set(g.edges) & set(plan.path)}
    private = {g.gate_id for g in pilot.gate_list if g.restricted}
    engine.set_gates(())
    before = [engine.route(b, origin=a, alternatives=False) for a, b in pairs]
    engine.set_gates(pilot.gate_list)
    after = [engine.route(b, origin=a, alternatives=False) for a, b in pairs]
    engine.set_gates([replace(g, locked_tag=False) for g in pilot.gate_list])  # fix round 1: the tag not used
    last = [engine.route(b, origin=a, alternatives=False) for a, b in pairs]
    engine.set_gates(pilot.gate_list)
    both = [(pair, x, y) for pair, x, y in zip(pairs, before, after) if x.ok and y.ok]
    gated_before = [x for x in before if x.ok and through(x)]
    cleared = sum(not through(y) for _, x, y in both if through(x))
    added = [y.eta_s - x.eta_s for _, x, y in both if y.path != x.path]
    misused = 0
    for (a, b), x, y in both:
        allowed = set().union(*(engine._behind(True).get(n, set()) for n in (a, b)))
        misused += bool(through(y) & private - allowed)
    seconds = lambda values: "none" if not values else (f"median {np.median(values):.0f} s, 95th percentile "
                                                        f"{np.quantile(values, .95):.0f} s, largest {max(values):.0f} s")
    newly = [y.eta_s - x.eta_s for x, y in zip(last, after) if x.ok and y.ok and y.path != x.path]
    lost = [y for x, y in zip(last, after) if x.ok and not y.ok]
    gated = lambda plans: sum(p.ok and bool(through(p)) for p in plans)
    limit = engine.cfg["gates"]["max_added_s"]
    engine.marks = {g.gate_id: "locked" for g in pilot.gate_list}
    none_free = slower = 0
    for (a, b), y in zip(pairs, after):
        if y.ok and through(y):
            free = engine.route(b, origin=a, alternatives=False)
            none_free += not free.ok
            slower += free.ok and free.eta_s - y.eta_s > limit
    engine.marks = {}
    spread = seconds(added)
    return ["## Gates", "",
            "| | gates treated as open | tag locked=yes ignored | tag locked=yes blocked (now) |", "|---|---|---|---|",
            f"| trips with a route | {sum(x.ok for x in before)} | {sum(x.ok for x in last)} | {sum(y.ok for y in after)} |",
            f"| routes passing a gate | {gated(before)} | {gated(last)} | {gated(after)} |", "",
            f"- blocking tagged-locked gates: {len(lost)} trips lose their route "
            f"({sum('locked gate' in y.message for y in lost)} of them say so); {len(newly)} routes change, "
            f"added time {seconds(newly)}", "",
            "Compared with gates treated as open:", "",
            f"- gate points on the routing map: {len(pilot.gate_list)}; tagged private or no access: {len(private)}; "
            f"tagged locked: {sum(g.locked_tag for g in pilot.gate_list)}",
            f"- routes passing a gate, before (gates treated as open): {len(gated_before)} of {sum(x.ok for x in before)}",
            f"- routes passing a gate, after: {sum(y.ok and bool(through(y)) for y in after)} of {sum(y.ok for y in after)}",
            f"- of the routes that passed a gate before, now gate-free: {cleared}",
            f"- still passing a gate because no gate-free route exists: {none_free}; because the gate-free route "
            f"adds more than {limit} s: {slower}",
            f"- routes passing a private gate: before {sum(bool(through(x) & private) for x in before if x.ok)}, "
            f"after {sum(bool(through(y) & private) for y in after if y.ok)} (only where the trip starts or ends inside)",
            f"- private gates passed by a trip that neither starts nor ends inside: {misused}",
            f"- trips that had a route before and have none now: {sum(x.ok and not y.ok for x, y in zip(before, after))}",
            f"- routes that changed: {len(added)}; added time (estimate): {spread}",
            f"- changed routes that add more than {limit} s (a private gate may not be used): "
            f"{sum(a > limit for a in added)}", ""]


def main():
    pilot = PilotMap()
    engine = pilot.engine()
    rng = random.Random(1)
    pairs = [tuple(rng.sample(engine.places, 2)) for _ in range(TRIPS)]

    def timed(a, b, **options):
        start = time.perf_counter()
        plan = engine.route(b, origin=a, **options)
        return plan, (time.perf_counter() - start) * 1000

    astar, dijkstra, full, largest, mismatch, broken, none = [], [], [], 0.0, 0, 0, 0
    metres, alternatives, plans = {}, [], []
    for a, b in pairs:
        x, t1 = timed(a, b, alternatives=False)
        y, t2 = timed(a, b, alternatives=False, use_heuristic=False)
        z, t3 = timed(a, b)
        astar.append(t1)
        dijkstra.append(t2)
        full.append(t3)
        largest = max(largest, abs(x.eta_s - y.eta_s))
        mismatch += x.ok != y.ok or abs(x.eta_s - y.eta_s) > 1e-6
        none += not x.ok
        for plan in [x, y, z, *z.alternatives]:
            broken += breaks_a_rule(engine.router, plan.path)
        if x.ok:
            plans.append((a, b, x))
            alternatives.append(len(z.alternatives))
            for source, share in x.shares.items():
                metres[source] = metres.get(source, 0) + share * x.metres

    closed_used = rerouted = stopped = 0
    for n, (a, b, plan) in enumerate(plans):  # close one segment in the middle of each route
        edge = plan.path[len(plan.path) // 2]
        engine.board.latest.clear()
        engine.board.apply(Update("bench", n, CLOSED, (edge,)))
        other = engine.route(b, origin=a)
        rerouted += other.ok
        stopped += not other.ok
        closed_used += any(edge in p.path for p in [other, *other.alternatives])
        broken += breaks_a_rule(engine.router, other.path)
    engine.board.latest.clear()

    total = sum(metres.values())
    q = lambda v: f"{np.median(v):.0f} ms median, {np.quantile(v, .95):.0f} ms at the 95th percentile"
    lines = ["# Routing engine on the pilot map", "",
             f"{TRIPS} random pairs of road nodes (seed 1). Bus speeds as of {pilot.latest_time():%d %b %H:%M} UTC. "
             "ETAs are estimates, not validated for ambulances.", "",
             "## Rules loaded", "",
             f"- turn restrictions: {dict(pilot.restriction_counts)}; {len(engine.router.banned)} banned edge sequences",
             f"- directed segments not used: {pilot.unusable_counts}", "",
             "## A* against Dijkstra", "",
             f"- routes found: {len(plans)}; no route: {none}",
             f"- cost mismatches: {mismatch} (largest difference {largest:.6f} s)",
             f"- paths breaking a turn ban, one-way, U-turn or access rule: {broken}", "",
             *gate_section(pilot, engine, pairs),
             "## Calculation time", "",
             f"- A*, one route: {q(astar)}", f"- Dijkstra, one route: {q(dijkstra)}",
             f"- full answer (route, turns, alternatives): {q(full)}",
             f"- alternatives offered: none {alternatives.count(0)}, one {alternatives.count(1)}, "
             f"two {alternatives.count(2)}", "",
             "## Speed source, share of route length", "",
             "| source | share |", "|---|---|"]
    for source in ("a recent bus", "b usual bus", "c road-type median", "d assumption"):
        lines.append(f"| {source} | {metres.get(source, 0) / total:.1%} |")
    lines += ["", "## One segment closed in the middle of each route", "",
              f"- new route found: {rerouted}; no legal route: {stopped}",
              f"- answers that used the closed segment: {closed_used}"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bench_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
