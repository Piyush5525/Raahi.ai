"""Which window of recent BUS speeds to use: 15, 20 or 30 minutes. From the recorded data.

    python backend/src/bus_windows.py          # writes backend/results/eta/windows.md
"""
import statistics

from eta_network import CFG, ROOT
from slowdowns import STEP_S, signalled_links, traversal_rows, windows

OUT = ROOT / "results" / "eta" / "windows.md"
MINUTES = (15, 20, 30)
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")


def coverage(speeds, lengths, times):
    """Share of road length (the links in lengths) with a speed, averaged over the times."""
    total = sum(lengths.values())
    return statistics.fmean(sum(m for link, m in lengths.items() if (link, t) in speeds) / total for t in times)


def error(speeds, rows, ahead_s=STEP_S):
    """(middle relative error, comparisons): each window speed against the median of the next buses, 2 or more."""
    after = {}
    for link, bus, t, kmh in zip(rows.link, rows.bus, rows.t_out, rows.kmh):
        after.setdefault((link, int(-(-t // ahead_s) - 1) * ahead_s), []).append((bus, kmh))
    off = []
    for key, kmh in speeds.items():
        seen = after.get(key, [])
        if len({b for b, _ in seen}) >= 2:
            next_kmh = statistics.median(k for _, k in seen)
            off.append(abs(kmh - next_kmh) / next_kmh)
    return (statistics.median(off) if off else None), len(off)


def choose(errors, leeway=0.01):
    """The longest window no more than leeway worse than the shortest one."""
    return max(m for m, e in errors.items() if e is not None and e <= errors[min(errors)] + leeway)


def main():
    rows, world, hours = traversal_rows()
    main_links = {n: world.links.length[n] for n, link in enumerate(world.links.links)
                  if world.network.edges[link[0]].highway.removesuffix("_link") in MAIN}
    times = sorted({int(t // STEP_S + 1) * STEP_S for t in rows.t_out})
    every = {m: windows(rows, window_s=m * 60) for m in MINUTES}
    name_of = {n: world.links.name[n] for n in main_links if not world.links.name[n].startswith("unnamed")}
    roads = len(set(name_of.values()))

    def named(speeds):
        at = {}
        for link, t in speeds:
            if link in name_of:
                at.setdefault(t, set()).add(name_of[link])
        return statistics.fmean(len(at.get(t, ())) for t in times)

    lines = ["# Recent BUS speed windows", "",
             f"{len(hours)} hours of recorded data. Main roads: {len(main_links)} links, "
             f"{sum(main_links.values()) / 1000:.0f} km (both directions). A link needs "
             f"{CFG['times']['min_buses']} buses in the window. Error: how far the window's speed is from what the "
             "buses of the next 5 minutes did (middle value). Errors are compared only where all three windows "
             "have a speed.", "",
             "| window | main road length with a speed | all roads | error | comparisons |", "|---|---|---|---|---|"]
    shared = set.intersection(*(set(s) for s in every.values()))
    every_length = dict(enumerate(world.links.length))
    errors = {}
    for m, speeds in every.items():
        errors[m], n = error({k: speeds[k] for k in shared}, rows)
        lines.append(f"| {m} min | {coverage(speeds, main_links, times):.1%} | "
                     f"{coverage(speeds, every_length, times):.1%} | "
                     f"{'-' if errors[m] is None else format(errors[m], '.0%')} | {n} |")
    lines += ["", f"Named main roads with a speed on at least one stretch, at an average moment (of {roads}): "
              + ", ".join(f"{m} min {named(s):.0f}" for m, s in every.items()) + ".",
              "", f"Longest good window: {choose(errors)} minutes (predicts no more than 1 point worse than 15).",
              "The app uses 30 minutes. The recorder keeps 20; the app keeps the rest itself (backend/src/live_bus.py).",
              f"Links left out elsewhere for traffic signals: {len(signalled_links(world))}. They are kept here.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
