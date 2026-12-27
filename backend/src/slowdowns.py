"""How long real slowdowns last, from the recorded BUS data. These are bus speeds, never car or ambulance speeds.

    python backend/src/slowdowns.py            # writes backend/results/eta/slowdowns.md

Time at bus stops is left out of each timing (System 4), links with a mapped traffic signal are left out, and a link
counts only when at least 5 buses passed in the window. Reads completed hourly files; changes nothing in them.
"""
import math
import statistics

import numpy as np
import pandas as pd

from eta_network import CFG, ROOT, signal_points

WINDOW_S, STEP_S = 900, 300
USUAL_WINDOWS = 12       # an hour of windows before a link has a "usual" speed
SLOW_SHARE = 0.6         # ASSUMPTION, as in backend/config/route.yaml
WANTED, WANTED_DAYS = 100, 3   # ASSUMPTION: fewer finished slowdowns or days than this is not enough
SIGNAL_M = 30
CACHE = ROOT / "data" / "eta" / "slowdowns"
OUT = ROOT / "results" / "eta" / "slowdowns.md"


def windows(rows, window_s=WINDOW_S, step_s=STEP_S, min_buses=CFG["times"]["min_buses"]):
    """rows: link, bus, t_out, kmh. {(link, window end): median km/h}, only where enough buses passed."""
    found = {}
    for link, bus, t, kmh in zip(rows.link, rows.bus, rows.t_out, rows.kmh):
        end = math.ceil(t / step_s) * step_s
        while end - t < window_s:
            found.setdefault((link, end), []).append((bus, kmh))
            end += step_s
    return {key: float(statistics.median(k for _, k in seen)) for key, seen in found.items()
            if len({b for b, _ in seen}) >= min_buses}


def episodes(speeds, usual_windows=USUAL_WINDOWS, slow_share=SLOW_SHARE, step_s=STEP_S):
    """Runs of slow windows. complete: a normal window was seen just before and just after."""
    by_link = {}
    for (link, t), kmh in speeds.items():
        by_link.setdefault(link, {})[t] = kmh
    out = []
    for link, series in sorted(by_link.items()):
        if len(series) < usual_windows:
            continue
        limit = slow_share * statistics.median(series.values())
        for t in sorted(series):
            if series[t] >= limit or series.get(t - step_s, limit) < limit:
                continue  # not the first slow window of a run
            end = t
            while series.get(end + step_s, limit) < limit:
                end += step_s
            out.append({"link": link, "start": t, "minutes": (end - t + step_s) // 60,
                        "complete": t - step_s in series and end + step_s in series})
    return out


def summary(found, days):
    done = sorted(e["minutes"] for e in found if e["complete"])
    enough = len(done) >= WANTED and days >= WANTED_DAYS
    needed = None
    if done:
        needed = max(math.ceil(WANTED * days / len(done)), WANTED_DAYS) - days
    return {"complete": len(done), "cut_off": len(found) - len(done), "days": days, "enough": enough,
            "median_minutes": statistics.median(done) if done else None,
            "quarter_minutes": float(np.percentile(done, 25)) if done else None,
            "three_quarter_minutes": float(np.percentile(done, 75)) if done else None,
            "more_days_needed": 0 if enough else needed}


def traversal_rows():
    """Every timed link traversal of every completed hour, with its speed without likely stop time."""
    import system4

    world, files, frames = system4.Map(), system4.completed_hours(), []
    CACHE.mkdir(parents=True, exist_ok=True)
    for hour, path in files.items():
        done = system4.WORK / "hours" / f"{hour:%Y%m%dT%HZ}.parquet"
        if not done.exists():
            done = CACHE / done.name
        if not done.exists():
            table, _, _ = system4.process_hour(hour, files, world)
            table.to_parquet(done)
        frames.append(pd.read_parquet(done))
    rows = pd.concat(frames, ignore_index=True)
    rows["kmh"] = rows.link.map(lambda n: world.links.length[n]) / rows.seconds_without_stop * 3.6
    return rows, world, sorted(files)


def signalled_links(world, within=SIGNAL_M):
    signals = signal_points(world.project)
    from shapely.geometry import Point

    points = [Point(x, y) for x, y in signals]
    return {n for n, line in enumerate(world.links.line) if any(line.distance(p) <= within for p in points)}


def main():
    rows, world, hours = traversal_rows()
    signalled = signalled_links(world)
    kept = rows[~rows.link.isin(signalled)]
    days = len({h.date() for h in hours})  # UTC days with data
    lines = ["# How long slowdowns last (recorded BUS data)", "",
             f"Hours of data: {len(hours)} over {days} day(s). Links: {len(world.links.length)}, of which "
             f"{len(signalled)} have a mapped traffic signal within {SIGNAL_M} m and are left out. Timed passes "
             f"used: {len(kept):,} of {len(rows):,}.", "",
             "| buses needed in 15 min | links with a usual speed | finished slowdowns | cut off | middle length | "
             "half of them between |", "|---|---|---|---|---|---|"]
    results = {}
    for need in (5, 3):
        speeds = windows(kept, min_buses=need)
        counts = {}
        for link, _ in speeds:
            counts[link] = counts.get(link, 0) + 1
        s = summary(episodes(speeds), days)
        results[need] = s
        middle = "none" if s["median_minutes"] is None else f"{s['median_minutes']:g} min"
        half = "-" if s["median_minutes"] is None else \
            f"{s['quarter_minutes']:g} and {s['three_quarter_minutes']:g} min"
        lines.append(f"| {need} | {sum(c >= USUAL_WINDOWS for c in counts.values())} | {s['complete']} | "
                     f"{s['cut_off']} | {middle} | {half} |")
    main_rule = results[5]
    verdict = "Enough data." if main_rule["enough"] else (
        f"**Not enough data.** Wanted: {WANTED} finished slowdowns over at least {WANTED_DAYS} days. "
        + (f"About {main_rule['more_days_needed']} more day(s) of recording are needed at this rate."
           if main_rule["more_days_needed"] is not None else "No finished slowdown yet, so no estimate of days."))
    lines += ["", verdict, "", "The usual speed here is the link's median over the recorded day, not by time of day, "
              "which needs several days. Windows overlap, so lengths are good to about 5 minutes.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
