"""500 random trips on the real pilot map: A* against Dijkstra, calculation time, speed sources, safety checks.

    python src/route_bench.py     # -> results/route/bench_report.md
"""
import random
import time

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
             f"- paths breaking a turn ban, one-way, U-turn or access rule: {broken}",
             f"- routes passing a mapped gate that may be locked: "
             f"{sum(any(i in pilot.notes for i in x.path) for _, _, x in plans)} of {len(plans)}", "",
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
