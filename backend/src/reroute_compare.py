"""SIMULATED trips on the pilot road map: how much does changing route for traffic really save?

    python backend/src/reroute_compare.py tune     # 300 trips; picks settings          -> backend/results/reroute/tuning.md
    python backend/src/reroute_compare.py test     # 500 new trips with config settings -> backend/results/reroute/test500.md

Nothing here is measured. Each trip gets invented traffic. The router does not see it perfectly: it learns of it
late, sometimes never, learns late that it has gone, some reports are doubtful and some of those are false, and the
true speed of each road differs from the one the router expects. Four ways are compared on the same trips: never
change route, the old rule, the new rule, and a perfect router that knows the future.
"""
import argparse
import csv
import heapq
import json
import math
import multiprocessing
import os
import random
import statistics
from functools import partial

# one thread per process: with 16 cores the number libraries otherwise set aside 600 MB in every worker
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(name, "1")

from route_engine import CFG, Speed, Trip
from route_map import ROOT, PilotMap

OUT = ROOT / "results" / "reroute"
STEP_S = 5
SHARE = CFG["traffic"]["simulated_share"]
# ALL ASSUMPTIONS of the simulation
EVENTS = (1, 3)             # per trip
STRETCH_M = (150, 600)      # length of road an event covers
SEEN_AFTER_S = (30, 240)    # the router learns this long after it starts, and after it ends
NEVER_SEEN = 0.15
OFF_ROUTE = 0.3             # share of events put on another way, not the first route
NOISE = 0.2                 # spread of the true speed around the expected one (log-normal sigma)
DOUBTFUL = 0.4              # share of observations that are doubtful ...
FALSE = 0.3                 # ... and of those, the share with no slowdown at all
AGE_S = (0, 600)            # how old the data behind an observation is
# (seed, when a jam starts as a share of the expected trip, how long it lasts)
SPLITS = {"tune": (11, lambda rng, eta: rng.uniform(0, 0.6) * eta, lambda rng: rng.uniform(120, 900)),
          "test": (97, lambda rng, eta: rng.uniform(-0.3, 0.8) * eta,
                   lambda rng: min(max(rng.lognormvariate(math.log(600), 0.8), 60), 2400))}
# new trips for a second single test, after the road-name fix: the same kinds of jam, another seed, nothing tuned
SPLITS["final"] = (211, *SPLITS["test"][1:])
OLD = {"min_saving_s": 60, "persist_s": 0, "far_weight": 0, "age_weight": 0, "weak_weight": 0, "near_factor": 1}
SETTINGS = tuple(OLD)
GRID = [("persist_s", (0, 300, 600, 1200)), ("min_saving_s", (45, 60, 90, 150, 240)), ("far_weight", (0, 0.5, 1, 2)),
        ("weak_weight", (0, 0.5, 1, 2)), ("age_weight", (0, 0.5, 1)), ("near_factor", (1, 0.75)),
        ("persist_s", (0, 300, 600, 1200)), ("min_saving_s", (45, 60, 90, 150, 240))]

engine = base = None


def start_worker():
    global engine, base
    engine = PilotMap().engine()
    base = list(engine.router.speeds)


def plain():
    engine.router.speeds, engine.live, engine.slow, engine.normal = list(base), set(), set(), base


def stretch(path, rng):
    """Some consecutive edges of a path."""
    net = engine.router.net
    wanted, first = rng.uniform(*STRETCH_M), rng.randrange(1, max(2, len(path) - 1))
    out, metres = [], 0.0
    for i in path[first:]:
        out.append(i)
        metres += net.edges[i].length
        if metres >= wanted:
            break
    return out


def make_trip(split, number):
    """The same trip every time for the same split and number."""
    seed, starts, lasts = SPLITS[split]
    rng = random.Random(f"{split} {seed} {number}")
    while True:
        origin, goal = rng.sample(engine.places, 2)
        plain()
        plan = engine.route(goal, origin=origin)
        if plan.ok and plan.metres >= 2000:
            break
    events = []
    for _ in range(rng.randint(*EVENTS)):
        other = plan.alternatives and rng.random() < OFF_ROUTE
        path = rng.choice(plan.alternatives).path if other else plan.path
        start = starts(rng, plan.eta_s)
        end = start + lasts(rng)
        lag = rng.uniform(*SEEN_AFTER_S)
        seen = rng.random() >= NEVER_SEEN
        weak = rng.random() < DOUBTFUL
        events.append({"edges": stretch(path, rng), "level": rng.choice(("slow", "heavy")), "start": start, "end": end,
                       "seen_from": max(start + lag, 0) if seen else math.inf, "seen_to": end + lag, "weak": weak,
                       "real": not (weak and rng.random() < FALSE), "age": rng.uniform(*AGE_S)})
    truth = [math.exp(rng.gauss(0, NOISE)) for _ in engine.router.net.edges]
    return {"origin": origin, "goal": goal, "events": events, "truth": truth, "metres": plan.metres}


def factor(events, i, t):
    return min([SHARE[e["level"]] for e in events if e["real"] and i in e["edges"] and e["start"] <= t < e["end"]],
               default=1.0)


def drive(trip, rule):
    """Seconds to arrive and how often the route changed. rule: None to never change for traffic."""
    net, events = engine.router.net, trip["events"]
    engine.cfg = {**CFG, "reroute": {**CFG["reroute"], **(rule or OLD)}}
    plain()
    ride = Trip(engine, engine.router.node_xy[trip["origin"]], engine.router.node_xy[trip["goal"]])
    t, next_check, shown, changes = 0.0, 0.0, {}, 0

    def true_speed(i):
        return base[i].kmh / 3.6 * trip["truth"][i] * factor(events, i, t)

    while True:
        if rule is not None:
            seen = {}
            for n, e in enumerate(events):
                if e["seen_from"] <= t < e["seen_to"]:
                    for i in e["edges"]:
                        if i not in seen or SHARE[e["level"]] < SHARE[events[seen[i]]["level"]]:
                            seen[i] = n
            # with nothing seen and nothing changed the first route is still the best: no need to look again
            if (seen != shown or t >= next_check) and (seen or shown or changes):
                shown, next_check = seen, t + engine.cfg["reroute"]["check_s"]
                speeds = list(base)
                for i, n in seen.items():
                    kmh = base[i].kmh * SHARE[events[n]["level"]]
                    speeds[i] = Speed(kmh, kmh, kmh, "SIMULATED traffic", events[n]["age"], events[n]["weak"])
                engine.router.speeds = speeds
                engine.live, engine.slow = set(seen), set(seen)
                version = ride.version
                ride.check(t)
                changes += ride.version != version
        left = STEP_S
        while left > 1e-9:
            if not ride.driven:
                ride.driven, ride.offset = [ride.route.path[0]], 0.0
            i = ride.route.path[ride.at]
            rest = net.edges[i].length - ride.offset
            metres = min(rest, true_speed(i) * left)
            if ride.at == len(ride.route.path) - 1 and metres >= rest - 1e-6:
                return t + STEP_S - left + rest / true_speed(i), changes
            left -= metres / true_speed(i)
            ride.advance(metres if metres < rest - 1e-6 else rest + 1e-6)
        t += STEP_S
        assert t < 4 * 3600, "a simulated trip did not arrive"


def perfect(trip):
    """The shortest possible arrival when every slowdown, past and future, is known."""
    router, net, events = engine.router, engine.router.net, trip["events"]
    engine.cfg = {**CFG, "reroute": {**CFG["reroute"], **OLD}}
    plain()
    origin, goal = trip["origin"], trip["goal"]
    barred, avoid = engine._closed_gates([origin, goal])
    usual = set(engine.route(goal, origin=origin, alternatives=False).path)
    usable = {i for i in engine.costs()
              if not any(g.gate_id in barred or (g.gate_id in avoid and i not in usual)
                         for g in engine.gates_on.get(i, ()))}
    slowed = {i for e in events if e["real"] for i in e["edges"]}

    def arrive(i, t):
        left, speed = net.edges[i].length, base[i].kmh / 3.6 * trip["truth"][i]
        if i not in slowed:
            return t + left / speed
        changes = sorted({x for e in events if e["real"] and i in e["edges"] for x in (e["start"], e["end"])})
        while True:
            v = speed * factor(events, i, t)
            until = next((x for x in changes if x > t), math.inf)
            if left / v <= until - t:
                return t + left / v
            left, t = left - v * (until - t), until

    best, queue = {}, []
    for i in net.out.get(origin, ()):
        if i in usable:
            state = (i, router.state_after((i,)))
            best[state] = arrive(i, 0.0)
            heapq.heappush(queue, (best[state], i, state[1]))
    while queue:
        t, i, memory = heapq.heappop(queue)
        if t > best[i, memory]:
            continue
        if net.edges[i].v == goal:
            return t
        for nxt in net.out.get(net.edges[i].v, ()):
            if nxt not in usable:
                continue
            remember = router.follow(i, memory, nxt)
            if remember is None:
                continue
            new = arrive(nxt, t)
            if new < best.get((nxt, remember), math.inf):
                best[nxt, remember] = new
                heapq.heappush(queue, (new, nxt, remember))
    return math.inf


def one(job, number):
    split, rules = job
    trip = make_trip(split, number)
    return [drive(trip, rule) for rule in rules]


def both(number, split="test"):
    """One test trip, all four ways."""
    new = {k: CFG["reroute"][k] for k in SETTINGS}
    trip = make_trip(split, number)
    never, old, newer = drive(trip, None), drive(trip, OLD), drive(trip, new)
    # the simulation steps 5 s at a time, so a driven time can beat the exact best by a few seconds
    return {"trip": number, "metres": round(trip["metres"]), "events": len(trip["events"]), "never_s": round(never[0]),
            "old_s": round(old[0]), "new_s": round(newer[0]),
            "perfect_s": round(min(perfect(trip), never[0], old[0], newer[0])),
            "old_changes": old[1], "new_changes": newer[1]}


def figures(saved):
    saved = [float(s) for s in saved]  # plain numbers: they are written to a file
    worse = [-s for s in saved if s <= -30]
    return {"mean": statistics.mean(saved), "helped": sum(s >= 30 for s in saved), "worse": len(worse),
            "worst": max([0.0] + [-s for s in saved]),
            "score": statistics.mean(saved) - 0.5 * statistics.mean(max(-s, 0.0) for s in saved)}


def interval(saved, draws=4000, seed=5):
    """95% interval of the mean, by resampling the trips."""
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(saved, k=len(saved))) for _ in range(draws))
    return means[int(0.025 * draws)], means[int(0.975 * draws)]


def row(name, f):
    return f"| {name} | {f['mean']:.1f} | {f['helped']} | {f['worse']} | {f['worst']:.0f} |"


def tune(pool, trips):
    numbers = range(trips)
    base_cache = ROOT / "data" / "eta" / f"tuning_never_{trips}.json"
    if base_cache.exists():
        never = json.loads(base_cache.read_text())
    else:
        never = [float(r[0][0]) for r in pool.map(partial(one, ("tune", [None])), numbers, chunksize=4)]
        base_cache.write_text(json.dumps(never))
        print("baseline done", flush=True)
    cache = ROOT / "data" / "eta" / f"tuning_{trips}.json"  # finished settings, so a stopped run carries on
    tried = {tuple(k): f for k, f in json.loads(cache.read_text())} if cache.exists() else {}

    def measure(rule):
        key = tuple(rule[k] for k in SETTINGS)
        if key not in tried:
            times = [r[0][0] for r in pool.map(partial(one, ("tune", [rule])), numbers, chunksize=4)]
            tried[key] = figures([a - b for a, b in zip(never, times)])
            cache.write_text(json.dumps(list(tried.items())))
            print(dict(zip(SETTINGS, key)), {k: round(v, 1) for k, v in tried[key].items()}, flush=True)
        return tried[key]

    chosen = dict(OLD)
    measure(chosen)
    for name, values in GRID:
        chosen = max(({**chosen, name: v} for v in values), key=lambda rule: measure(rule)["score"])
    lines = [f"# Tuning on {trips} SIMULATED trips (not evidence about real ambulance times)", "",
             "Seconds saved compared with never changing route. Score: mean saved minus half the mean lost.", "",
             "| " + " | ".join(SETTINGS) + " | mean saved | helped | worse | worst loss | score |",
             "|" + "---|" * (len(SETTINGS) + 5)]
    for key, f in sorted(tried.items(), key=lambda kv: -kv[1]["score"]):
        lines.append("| " + " | ".join(str(v) for v in key) + f" | {f['mean']:.1f} | {f['helped']} | {f['worse']} | "
                     f"{f['worst']:.0f} | {f['score']:.1f} |")
    lines += ["", "Chosen: " + ", ".join(f"{k} = {v}" for k, v in chosen.items()), ""]
    (OUT / "tuning.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[-2:]))


def test(pool, trips, split="test"):
    # finished trips are kept, so a run stopped by a full memory carries on; other settings start a new file
    name = "_".join(str(CFG["reroute"][k]) for k in SETTINGS)
    kept = ROOT / "data" / "eta" / f"{split}_{trips}_{name}.jsonl"
    rows = [json.loads(line) for line in kept.read_text().splitlines()] if kept.exists() else []
    with open(kept, "a") as out:
        for r in pool.imap(partial(both, split=split), range(len(rows), trips)):
            rows.append(r)
            out.write(json.dumps(r) + "\n")
            out.flush()
            if len(rows) % 50 == 0:
                print(f"{len(rows)} of {trips}", flush=True)
    with open(OUT / f"{split}500.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    lines = [f"# {len(rows)} new SIMULATED trips (not evidence about real ambulance times)", "",
             "New-rule settings: " + ", ".join(f"{k} = {CFG['reroute'][k]}" for k in SETTINGS), "",
             f"Never changing route for traffic: mean arrival {statistics.mean(r['never_s'] for r in rows):.0f} s.", "",
             "| compared with never changing | mean seconds saved | trips 30 s+ faster | trips 30 s+ worse | "
             "worst loss (s) |", "|---|---|---|---|---|"]
    for key, name in (("old_s", "old rule"), ("new_s", "new rule"), ("perfect_s", "perfect router")):
        lines.append(row(name, figures([r["never_s"] - r[key] for r in rows])))
    saved = [r["never_s"] - r["new_s"] for r in rows]
    low, high = interval(saved)
    f = figures(saved)
    clearly = low > 0 and f["helped"] >= 2 * f["worse"]
    lines += ["", f"New rule, 95% interval of the mean saving: {low:.1f} to {high:.1f} s.",
              f"Route changed on {sum(r['old_changes'] > 0 for r in rows)} trips (old) and "
              f"{sum(r['new_changes'] > 0 for r in rows)} (new).",
              f"**Clearly better than never changing: {'yes' if clearly else 'no'}.**", ""]
    (OUT / f"{split}500.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("tune", "test", "final"))
    parser.add_argument("--trips", type=int)
    parser.add_argument("--workers", type=int, default=4)  # each holds the whole map, about 400 MB
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with multiprocessing.Pool(args.workers, initializer=start_worker) as workers:
        if args.what == "tune":
            tune(workers, args.trips or 300)
        else:
            test(workers, args.trips or 500, args.what)
