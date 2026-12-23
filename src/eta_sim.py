"""SIMULATED trips on a FICTIONAL road network, with the true path and speed known.

Used to test System 4. Nothing here is real data, and the figures say nothing about Delhi.
Run: python src/eta_sim.py   (writes results/eta/sim_report.md)
"""
import numpy as np
from shapely.geometry import LineString

import eta_match
from eta_network import CFG, ROOT, Edge, Network, build_links
from eta_times import Links, traversals

NOISE_M, DROP, EVERY_S = 10.0, 0.15, (25.0, 45.0)


def world():
    """A grid of two-way streets (200 m blocks), a flyover over one of them and a road 20 m beside another."""
    xy = {(i, j): (200.0 * i, 200.0 * j) for i in range(7) for j in range(7)}
    xy.update({("p", i): (200.0 * i, 1220.0) for i in range(7)})  # parallel road 20 m north of the top street
    edges = []

    def two_way(a, b, highway, name, level=""):
        for u, v in ((a, b), (b, a)):
            edges.append(Edge(u, v, LineString([xy[u], xy[v]]), highway, name, level))

    for i in range(7):
        for j in range(7):
            if i < 6:
                two_way((i, j), (i + 1, j), "primary" if j == 2 else "residential", f"East {j}")
            if j < 6:
                two_way((i, j), (i, j + 1), "secondary" if i == 3 else "residential", f"North {i}")
    two_way((1, 2), (5, 2), "trunk", "Flyover", "bridge=yes|layer=1")  # same line as East 2 below it
    for i in range(6):
        two_way(("p", i), ("p", i + 1), "residential", "Service road")
    for i in (0, 6):
        two_way((i, 6), ("p", i), "residential", f"North {i}")
    return Network(edges)


def step(net, at_node, came, rng, keep):
    options = [i for i in net.out[at_node] if came is None or not net.reverse_of(came, i)]
    if came is not None and rng.random() < keep:
        same = [i for i in options if net.edges[i].name == net.edges[came].name]
        options = same or options
    return int(rng.choice(options))


def find(net, u, v, level=""):
    return next(i for i in net.out[u] if net.edges[i].v == v and net.edges[i].level == level)


def true_path(net, scenario, rng):
    if scenario in ("flyover", "road below"):
        j = 2
        middle = [find(net, (1, j), (5, j), "bridge=yes|layer=1")] if scenario == "flyover" else \
            [find(net, (i, j), (i + 1, j)) for i in range(1, 5)]
        return [find(net, (0, j), (1, j)), *middle, find(net, (5, j), (6, j))]
    if scenario == "parallel roads":
        return [find(net, (i, 6), (i + 1, 6)) for i in range(6)]
    if scenario == "U-turn":
        row = int(rng.choice([0, 1, 3, 4, 5]))
        out = [find(net, (i, row), (i + 1, row)) for i in range(0, 4)]
        return out + [find(net, (i + 1, row), (i, row)) for i in range(3, -1, -1)]
    path, node, came = [], (int(rng.integers(7)), int(rng.integers(7))), None
    for _ in range(14):
        came = step(net, node, came, rng, keep=0.7)
        path.append(came)
        node = net.edges[came].v
    return path


def drive(net, path, rng, stops=()):
    """Times and distances along the true path. stops: metres along the path where the bus waits 20 s."""
    s, t, clock, done = [0.0], [0.0], 0.0, 0.0
    waits = sorted(stops)
    for i in path:
        speed = rng.uniform(3.0, 12.0)
        for where in [w for w in waits if done < w <= done + net.edges[i].length]:
            clock += (where - s[-1]) / speed
            s += [where, where]
            t += [clock, clock + 20.0]
            clock += 20.0
        done += net.edges[i].length
        clock += (done - s[-1]) / speed
        s.append(done)
        t.append(clock)
    return np.array(s), np.array(t)


def position(net, path, d):
    for i in path:
        if d <= net.edges[i].length:
            p = net.edges[i].line.interpolate(d)
            return p.x, p.y
        d -= net.edges[i].length
    p = net.edges[path[-1]].line.interpolate(net.edges[path[-1]].length)
    return p.x, p.y


def observe(net, path, s, t, rng, noise=NOISE_M, drop=DROP):
    """Noisy fixes about 33 s apart, some missing."""
    fixes, clock = [], rng.uniform(0, 10)
    while clock < t[-1]:
        if not fixes or rng.random() >= drop:
            x, y = position(net, path, float(np.interp(clock, t, s)))
            fixes.append((clock, x + rng.normal(0, noise), y + rng.normal(0, noise)))
        clock += rng.uniform(*EVERY_S)
    return fixes


def run(scenario, trips, seed=1, noise=NOISE_M, drop=DROP):
    """Totals over many trips: what the matcher claimed, how much of it was right, and link speed errors."""
    net = world()
    links = Links(net, build_links(net))
    rng = np.random.default_rng(seed)
    total = {"steps": 0, "matched": 0, "claimed_m": 0.0, "right_m": 0.0, "true_m": 0.0, "wrong_level": 0,
             "wrong_edges": 0, "speed_errors": []}
    for _ in range(trips):
        path = true_path(net, scenario, rng)
        s, t = drive(net, path, rng)
        fixes = observe(net, path, s, t, rng, noise, drop)
        if len(fixes) < 2:
            continue
        runs, reasons = eta_match.match(net, fixes)
        total["steps"] += len(reasons)
        total["matched"] += sum(r is None for r in reasons)
        total["true_m"] += s[-1]
        truth = set(path)
        starts = np.concatenate([[0.0], np.cumsum([net.edges[i].length for i in path])])
        for r in runs:
            edges_in_run = np.concatenate([[0.0], np.cumsum([net.edges[i].length for i in r["path"]])])
            for k, i in enumerate(r["path"]):
                lo = max(edges_in_run[k], r["s"][0])
                hi = min(edges_in_run[k + 1], r["s"][-1])
                if hi - lo <= 1:
                    continue
                total["claimed_m"] += hi - lo
                if i in truth:
                    total["right_m"] += hi - lo
                else:
                    total["wrong_edges"] += hi - lo > 20
                    other_level = any(net.edges[j].level != net.edges[i].level and
                                      net.edges[j].line.distance(net.edges[i].line.interpolate(0.5, normalized=True)) < 1
                                      for j in truth)
                    total["wrong_level"] += other_level and hi - lo > 20
            for x in traversals(net, links, r, None):
                link = links.links[x["link"]]
                for k in range(len(path) - len(link) + 1):
                    if path[k:k + len(link)] == link:
                        true_s = np.interp(starts[k + len(link)], s, t) - np.interp(starts[k], s, t)
                        true_speed = links.length[x["link"]] / true_s
                        got = links.length[x["link"]] / x["seconds"]
                        total["speed_errors"].append(abs(got - true_speed) / true_speed)
                        break
    return total


def figures(total):
    errors = np.array(total["speed_errors"])
    return {"steps matched": total["matched"] / max(total["steps"], 1),
            "matched path that is right": total["right_m"] / max(total["claimed_m"], 1),
            "true path recovered": min(total["right_m"] / max(total["true_m"], 1), 1.0),
            "segments on the wrong level": int(total["wrong_level"]),
            "link speed error, median": float(np.median(errors)) if len(errors) else None,
            "link speed error, 9 in 10 below": float(np.quantile(errors, .9)) if len(errors) else None,
            "link traversals": len(errors)}


SCENARIOS = {"random routes": 300, "parallel roads": 100, "flyover": 100, "road below": 100, "U-turn": 100}


def main():
    show = lambda v: "none" if v is None else str(v) if isinstance(v, int) else f"{v:.1%}"
    results = {name: figures(run(name, trips)) for name, trips in SCENARIOS.items()}
    results["random routes, 20 m noise"] = figures(run("random routes", 300, noise=20.0))
    results["random routes, 40 % missing"] = figures(run("random routes", 300, drop=0.4))
    head = list(next(iter(results.values())))
    lines = ["# System 4 matching and speed: SIMULATED trips on a FICTIONAL network", "",
             f"Fixes every {EVERY_S[0]:.0f}-{EVERY_S[1]:.0f} s, GPS noise {NOISE_M:.0f} m, {DROP:.0%} missing, "
             "seed 1. Not real data.", "",
             "| scenario | trips | " + " | ".join(head) + " |", "|" + "---|" * (len(head) + 2)]
    for name, row in results.items():
        lines.append(f"| {name} | {SCENARIOS.get(name, 300)} | " + " | ".join(show(row[h]) for h in head) + " |")
    out = ROOT / "results" / "eta"
    out.mkdir(parents=True, exist_ok=True)
    (out / "sim_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
