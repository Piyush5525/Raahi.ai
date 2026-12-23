"""SIMULATED trips with and without rerouting on the pilot road map.

    python src/reroute_compare.py [--trips 200] [--seed 1]     # writes results/reroute/

Nothing here is measured. Each trip gets invented traffic on or near its first route. The router does not see it
perfectly: it learns of it late, sometimes never, and learns late that it has gone; and the true speed of each road
differs from the one the router expects. So rerouting can make a trip slower, and those trips are counted.
"""
import argparse
import csv
import math
import random
import statistics
from datetime import datetime, timezone

from route_engine import Trip
from route_map import ROOT, PilotMap
from traffic import CFG, Traffic

OUT = ROOT / "results" / "reroute"
STEP_S = 5
# ALL ASSUMPTIONS of the simulation
EVENTS = (1, 3)             # per trip
STRETCH_M = (150, 600)      # length of road an event covers
LASTS_S = (120, 900)
SEEN_AFTER_S = (30, 240)    # the router learns this long after it starts, and after it ends
NEVER_SEEN = 0.15
OFF_ROUTE = 0.3             # share of events put on another way, not the first route
NOISE = 0.2                 # spread of the true speed around the expected one (log-normal sigma)


def stretch(net, path, rng):
    """Some consecutive edges of a path."""
    wanted, first = rng.uniform(*STRETCH_M), rng.randrange(1, max(2, len(path) - 1))
    out, metres = [], 0.0
    for i in path[first:]:
        out.append(i)
        metres += net.edges[i].length
        if metres >= wanted:
            break
    return out


def events_for(engine, plan, rng):
    net, out = engine.router.net, []
    for _ in range(rng.randint(*EVENTS)):
        other = plan.alternatives and rng.random() < OFF_ROUTE
        path = rng.choice(plan.alternatives).path if other else plan.path
        start = rng.uniform(0, 0.6 * plan.eta_s)
        end = start + rng.uniform(*LASTS_S)
        lag = rng.uniform(*SEEN_AFTER_S)
        seen = rng.random() >= NEVER_SEEN
        out.append({"edges": stretch(net, path, rng), "level": rng.choice(("slow", "heavy")), "start": start,
                    "end": end, "seen_from": start + lag if seen else math.inf, "seen_to": end + lag})
    return out


def drive(engine, base, origin, goal, events, truth, rerouting):
    """Seconds to arrive, how often the route changed. truth: edge -> factor on the expected speed."""
    net, traffic = engine.router.net, Traffic(base)
    share = CFG["traffic"]["simulated_share"]
    engine.router.speeds, engine.live, engine.slow = list(base), set(), set()
    trip = Trip(engine, engine.router.node_xy[origin], engine.router.node_xy[goal])
    t, next_check, shown, changes = 0.0, 0.0, {}, 0

    def true_speed(i):
        factor = min([share[e["level"]] for e in events if i in e["edges"] and e["start"] <= t < e["end"]], default=1.0)
        return base[i].kmh / 3.6 * truth[i] * factor

    while True:
        if rerouting:
            seen = {}
            for e in events:
                if e["seen_from"] <= t < e["seen_to"]:
                    for i in e["edges"]:
                        if i not in seen or share[e["level"]] < share[seen[i]]:
                            seen[i] = e["level"]
            if seen != shown or t >= next_check:
                shown, next_check = seen, t + engine.cfg["reroute"]["check_s"]
                traffic.simulated = dict(seen)
                engine.router.speeds = traffic.speeds(datetime.now(timezone.utc))
                engine.router.vmax = max(s.kmh for s in engine.router.speeds) / 3.6
                engine.live, engine.slow = set(seen), set(seen)
                version = trip.version
                trip.check(t)
                changes += trip.version - version
        left = STEP_S
        while left > 1e-9:
            if not trip.driven:
                trip.driven, trip.offset = [trip.route.path[0]], 0.0
            i = trip.route.path[trip.at]
            rest = net.edges[i].length - trip.offset
            metres = min(rest, true_speed(i) * left)
            if trip.at == len(trip.route.path) - 1 and metres >= rest - 1e-6:
                return t + STEP_S - left + rest / true_speed(i), changes
            left -= metres / true_speed(i)
            trip.advance(metres if metres < rest - 1e-6 else rest + 1e-6)
        t += STEP_S
        assert t < 4 * 3600, "a simulated trip did not arrive"


def main(trips=200, seed=1):
    pilot = PilotMap()
    engine = pilot.engine()
    base, net = list(engine.router.speeds), engine.router.net
    rng = random.Random(seed)
    rows = []
    while len(rows) < trips:
        origin, goal = rng.sample(engine.places, 2)
        engine.router.speeds, engine.live, engine.slow = list(base), set(), set()
        plan = engine.route(goal, origin=origin)
        if not plan.ok or plan.metres < 2000:
            continue
        events = events_for(engine, plan, rng)
        truth = [math.exp(rng.gauss(0, NOISE)) for _ in net.edges]
        fixed, _ = drive(engine, base, origin, goal, events, truth, rerouting=False)
        moving, changes = drive(engine, base, origin, goal, events, truth, rerouting=True)
        rows.append({"trip": len(rows) + 1, "metres": round(plan.metres), "events": len(events),
                     "without_s": round(fixed), "with_s": round(moving), "saved_s": round(fixed - moving),
                     "changes": changes})
        if len(rows) % 25 == 0:
            print(f"{len(rows)} of {trips}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "trips.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "summary.md").write_text(report(rows, seed), encoding="utf-8")
    print(report(rows, seed))


def report(rows, seed):
    saved = [r["saved_s"] for r in rows]
    better, worse = [s for s in saved if s >= 30], [-s for s in saved if s <= -30]
    changed = [r for r in rows if r["changes"]]
    mean = lambda values: statistics.mean(values) if values else 0.0
    return "\n".join([
        f"# SIMULATED trips with and without rerouting ({len(rows)} trips, seed {seed})", "",
        "Invented traffic on the real road map. Not evidence about real ambulance times.", "",
        "| | |", "|---|---|",
        f"| Mean arrival without rerouting | {mean([r['without_s'] for r in rows]):.0f} s |",
        f"| Mean arrival with rerouting | {mean([r['with_s'] for r in rows]):.0f} s |",
        f"| Mean time saved, all trips | {mean(saved):.0f} s (median {statistics.median(saved):.0f} s) |",
        f"| Trips where the route changed | {len(changed)} |",
        f"| Trips at least 30 s faster | {len(better)} (mean {mean(better):.0f} s, most {max(better, default=0):.0f} s) |",
        f"| Trips within 30 s | {len(rows) - len(better) - len(worse)} |",
        f"| Trips at least 30 s **WORSE** | {len(worse)} (mean {mean(worse):.0f} s, most {max(worse, default=0):.0f} s) |",
        f"| Most route changes on one trip | {max(r['changes'] for r in rows)} |", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--trips", type=int, default=200)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    main(args.trips, args.seed)
