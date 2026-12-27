"""System 4 end-of-day update: completed hourly bus files -> usual BUS speeds per road link.

    python src/system4.py update          # processes hours not yet done, then rebuilds the tables and report
    python src/system4.py update --redo   # processes every completed hour again

Only completed hours are read, and nothing in data/delhi_bus/live is changed. Everything that holds single
buses or their times stays in data/ (not committed). Speeds are BUS speeds, never car or ambulance speeds.
"""
import argparse
import hashlib
import json
import time
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

import eta_match
from eta_network import CFG, ROOT, build_links, from_graphml, projector, signal_points
from eta_times import Links, summarise, traversals

LIVE = ROOT / "data" / "delhi_bus" / "live"
GTFS = ROOT / "data" / "delhi_bus" / "delhi_buses_static_gtfs_v1.zip"
MAP = ROOT / "data" / "eta" / "aiims_roads.graphml"
WORK = ROOT / "data" / "eta" / "system4"
OUT = ROOT / "results" / "eta"
IST = timedelta(hours=5, minutes=30)
LAG_S = 300  # an hour's results cover :55 of the hour before to :55, so late-arriving fixes are not lost
PREVIEWS = 5


def hour_of(path):
    return datetime.strptime(path.stem.split("_")[1], "%Y%m%dT%HZ").replace(tzinfo=timezone.utc)


def completed_hours():
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return {hour_of(p): p for p in sorted(LIVE.glob("buses_*.parquet")) if hour_of(p) < now}


def fingerprint():
    """Changes when the settings, the code or the map change, so that old results are redone."""
    digest = hashlib.sha256()
    for path in [ROOT / "config" / "eta.yaml", *sorted((ROOT / "src").glob("eta_*.py")), ROOT / "src" / "system4.py"]:
        digest.update(path.read_bytes())
    digest.update(str(MAP.stat().st_size).encode())
    return digest.hexdigest()[:12]


def static_stops():
    """Stop places and, per route, the stops it serves (from the static GTFS)."""
    cache = WORK / "route_stops.json"
    with zipfile.ZipFile(GTFS) as z:
        stops = pd.read_csv(z.open("stops.txt"), dtype={"stop_id": str})
        if cache.exists():
            routes = json.loads(cache.read_text())
        else:
            trips = pd.read_csv(z.open("trips.txt"), usecols=["route_id", "trip_id"], dtype=str)
            times = pd.read_csv(z.open("stop_times.txt"), usecols=["trip_id", "stop_id"], dtype=str)
            joined = times.merge(trips, on="trip_id")[["route_id", "stop_id"]].drop_duplicates()
            routes = {r: sorted(g.stop_id) for r, g in joined.groupby("route_id")}
            cache.write_text(json.dumps(routes))
    return stops, {r: set(s) for r, s in routes.items()}


class Map:
    def __init__(self):
        self.project = projector()
        self.network = from_graphml(MAP, self.project)
        stops, self.route_stops = static_stops()
        x, y = self.project(stops.stop_lon.to_numpy(), stops.stop_lat.to_numpy())
        self.links = Links(self.network, build_links(self.network), stops=list(zip(stops.stop_id, x, y)),
                           signals=signal_points(self.project))


def load_rows(paths, project):
    frame = pd.concat([pd.read_parquet(p, columns=["bus", "route_id", "trip_id", "lat", "lon", "position_time",
                                                   "fetched_time"]) for p in paths])
    frame["x"], frame["y"] = project(frame.lon.to_numpy(), frame.lat.to_numpy())
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    frame["t"] = (frame.position_time - epoch).dt.total_seconds()
    frame["age_s"] = (frame.fetched_time - frame.position_time).dt.total_seconds()
    return frame[["bus", "route_id", "trip_id", "x", "y", "t", "age_s"]]


def process_hour(hour, files, world):
    """Match one completed hour (with the hour before as context)."""
    paths = [files[h] for h in (hour - timedelta(hours=1), hour) if h in files]
    frame = load_rows(paths, world.project)
    start = hour.timestamp() - LAG_S
    end = start + 3600
    reasons, cuts, found, candidates = Counter(), Counter(), [], []
    stats = Counter()
    for bus, group in frame.groupby("bus", sort=True):
        rows = group.to_dict("records")
        trips, _ = eta_match.split_trips(rows)
        inside = [r for r in rows if start <= r["t"] < end]
        stats["fixes"] += len(inside)
        cuts.update(eta_match.split_trips(inside)[1])
        for trip in trips:
            steps_here = [k for k in range(len(trip) - 1) if start <= trip[k + 1]["t"] < end]
            if not steps_here:
                continue
            fixes = [(r["t"], r["x"], r["y"]) for r in trip]
            runs, why = eta_match.match(world.network, fixes)
            stats["steps"] += len(steps_here)
            stats["matched"] += sum(why[k] is None for k in steps_here)
            stats["fixes in trips"] += sum(start <= r["t"] < end for r in trip)
            reasons.update(why[k] for k in steps_here if why[k])
            served = world.route_stops.get(trip[0]["route_id"])
            delay = float(np.median([r["age_s"] for r in trip]))
            for run in runs:
                dropped = []
                for x in traversals(world.network, world.links, run, served, dropped=dropped):
                    if start <= x["t_out"] < end:
                        found.append({**x, "bus": bus, "feed_delay_s": delay})
                stats.update(f"not timed: {why}" for why, t_out in dropped if start <= t_out < end)
            if len(fixes) >= 8:
                share = sum(w is None for w in why) / len(why)
                candidates.append((share, len(fixes), fixes, runs, why))
    stats["buses"] = int(frame[(frame.t >= start) & (frame.t < end)].bus.nunique())
    info = {"hour_utc": hour.strftime("%Y-%m-%dT%H"), "stats": dict(stats), "unmatched": dict(reasons),
            "trip_cuts": dict(cuts)}
    return pd.DataFrame(found), info, candidates


def previews(world, candidates, hour):
    """Five trips on the map: what the matcher did with them. No bus, route or exact time is shown."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = OUT / "previews"
    folder.mkdir(parents=True, exist_ok=True)
    ordered = sorted(candidates, key=lambda c: (c[0], -c[1], c[2][0][1]))
    picks = sorted({int(i) for i in np.linspace(len(ordered) - 1, len(ordered) * 0.25, PREVIEWS)}) if ordered else []
    label = f"{hour - timedelta(seconds=LAG_S) + IST:%d %b, hour %H:%M}-{hour + timedelta(seconds=3600 - LAG_S) + IST:%H:%M} IST"
    for number, pick in enumerate(picks, 1):
        share, _, fixes, runs, why = ordered[pick]
        xy = np.array([(x, y) for _, x, y in fixes])
        lo, hi = xy.min(0) - 150, xy.max(0) + 150
        side = max(hi - lo)
        mid = (lo + hi) / 2
        lo, hi = mid - side / 2, mid + side / 2
        fig, ax = plt.subplots(figsize=(10, 10))
        for edge in world.network.edges:
            bx = edge.line.bounds
            if bx[2] < lo[0] or bx[0] > hi[0] or bx[3] < lo[1] or bx[1] > hi[1]:
                continue
            ax.plot(*edge.line.xy, color="#c8963c" if edge.level else "#cccccc", lw=2.5 if edge.level else 0.8)
        for run in runs:
            for k, i in enumerate(run["path"]):
                line = world.network.edges[i].line
                offset = sum(world.network.edges[j].length for j in run["path"][:k])
                a, b = max(run["s"][0] - offset, 0), min(run["s"][-1] - offset, line.length)
                if b > a:
                    part = np.array([line.interpolate(d).coords[0] for d in np.linspace(a, b, 20)])
                    ax.plot(part[:, 0], part[:, 1], color="#1f5fd0", lw=4, alpha=0.7)
        for k, reason in enumerate(why):
            if reason:
                ax.plot(xy[k:k + 2, 0], xy[k:k + 2, 1], color="#d03030", lw=1.2, ls="--")
        ax.scatter(xy[:, 0], xy[:, 1], s=28, color="black", zorder=5)
        for n, (x, y) in enumerate(xy, 1):
            ax.annotate(str(n), (x, y), textcoords="offset points", xytext=(5, 4), fontsize=9, zorder=6)
        ax.set_xlim(lo[0], hi[0])
        ax.set_ylim(lo[1], hi[1])
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f"Preview {number}: {label}. {share:.0%} of steps matched.\n"
                     "black = bus positions in order, blue = matched path, red dashed = left unmatched, "
                     f"orange = flyover/tunnel. Box is {side:.0f} m wide.", fontsize=10)
        fig.savefig(folder / f"match_{number}.png", dpi=110, bbox_inches="tight")
        plt.close(fig)
    return len(picks)


def usual_speeds(table, links):
    """Across all days: speed per link for each 15 minutes of the day (IST)."""
    size = CFG["times"]["bin_min"] * 60
    local = (table.t_in + table.t_out) / 2 + IST.total_seconds()
    table = table.assign(of_day=(local % 86400 // size * size).astype(int), day=(local // 86400).astype(int),
                         kmh=table.link.map(lambda n: links.length[n]) / table.seconds * 3.6,
                         kmh_without_stop=table.link.map(lambda n: links.length[n]) / table.seconds_without_stop * 3.6)
    table["bus_day"] = table.bus + ":" + table.day.astype(str)
    out = table.groupby(["link", "of_day"]).agg(
        bus_speed_kmh=("kmh", "median"), p25_kmh=("kmh", lambda v: v.quantile(.25)),
        p75_kmh=("kmh", lambda v: v.quantile(.75)), bus_speed_without_stop_kmh=("kmh_without_stop", "median"),
        bus_days=("bus_day", "nunique"), days=("day", "nunique"), last_seen=("t_out", "max")).reset_index()
    out["low_data"] = out.bus_days < CFG["times"]["min_buses"]
    out["time_ist"] = out.of_day.map(lambda s: f"{s // 3600:02d}:{s % 3600 // 60:02d}")
    out["link_name"] = out.link.map(lambda n: links.name[n])
    out["last_seen"] = pd.to_datetime(out.last_seen.astype("int64"), unit="s", utc=True)
    return out.drop(columns="of_day")


def report(world, table, infos, summary, usual):
    total, unmatched, cuts = Counter(), Counter(), Counter()
    for info in infos:
        total.update(info["stats"])
        unmatched.update(info["unmatched"])
        cuts.update(info["trip_cuts"])
    links = world.links
    percent = lambda a, b: f"{a / b:.1%}" if b else "none"
    enough = summary[~summary.low_data] if len(summary) else summary
    seen = set(table.link) if len(table) else set()
    ist = lambda stamp: (stamp + IST).strftime("%d %b %H:%M")
    lines = ["# System 4: usual BUS speeds, real data", "",
             "Bus speeds worked out from positions. Not car or ambulance speeds.", "",
             f"Hours used (UTC): {', '.join(i['hour_utc'] + 'h' for i in infos)}. Each covers from 5 minutes before "
             "the hour to 5 minutes before its end; a partly recorded hour counts only what was recorded.", "",
             "## Matching", "",
             f"- bus fixes: {total['fixes']}; in trips of 3+ fixes: {total['fixes in trips']} "
             f"({percent(total['fixes in trips'], total['fixes'])})",
             f"- steps (fix to next fix) in trips: {total['steps']}; matched: {total['matched']} "
             f"(**match rate {percent(total['matched'], total['steps'])}**)", "",
             "| why a step was not matched | steps | share of all steps |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {percent(v, total['steps'])} |" for k, v in unmatched.most_common()]
    lines += ["", "Trip cuts and dropped fixes: " + (", ".join(f"{k} {v}" for k, v in cuts.items() if v) or "none"),
              "", "## Coverage", "",
              f"- links: {len(links.links)} (median length {np.median(links.length):.0f} m; "
              f"{sum(300 <= x <= 500 for x in links.length)} are 300-500 m, {sum(x < 300 for x in links.length)} shorter)",
              f"- link traversals timed: {len(table)}; not timed: "
              + (", ".join(f"{k[11:]} {v}" for k, v in total.items() if k.startswith("not timed: ")) or "none"),
              f"- links with any data: {len(seen)} ({percent(len(seen), len(links.links))} of links, "
              f"{percent(sum(links.length[n] for n in seen), sum(links.length))} of length)",
              f"- link + 15 minute cells with data: {len(summary)}; with 5+ buses: {len(enough)} "
              f"({percent(len(enough), len(summary))})",
              f"- links with 5+ buses in at least one 15 minutes: {enough.link.nunique() if len(enough) else 0}",
              f"- usual-speed cells (link + time of day, all days) with 5+ bus-days: "
              f"{int((~usual.low_data).sum()) if len(usual) else 0} of {len(usual)}"]
    if len(table):
        flagged = table[table.stop_time_flagged]
        lines += ["", "## Stops", "",
                  f"- traversals with likely stop time: {len(flagged)} ({percent(len(flagged), len(table))}); "
                  f"{int(flagged.stop_beside_signal.sum())} of them beside a traffic signal, where stop and signal "
                  "waiting cannot be told apart"]
        if len(enough):
            lines.append(f"- median over 5+ bus cells: {enough.bus_speed_kmh.median():.1f} km/h with stop time, "
                         f"{enough.bus_speed_without_stop_kmh.median():.1f} km/h without")
        lines += ["", "## Example links at different times (IST)", "",
                  "| link | road | length m | 15 min from | bus speed km/h (p25-p75) | without stop time | buses | note |",
                  "|---|---|---|---|---|---|---|---|"]
        named = summary[~summary.link_name.str.startswith("unnamed")]
        good = named[~named.low_data].groupby("link").size()
        order = named.groupby("link").buses.sum().to_frame().assign(good=good).fillna(0)
        for n in order.sort_values(["good", "buses"], ascending=False).head(4).index:
            for r in named[named.link == n].sort_values("bin_start_utc").head(6).itertuples():
                lines.append(f"| {n} | {r.link_name} | {r.link_length_m} | {ist(r.bin_start_utc)} | "
                             f"{r.bus_speed_kmh:.1f} ({r.p25_kmh:.1f}-{r.p75_kmh:.1f}) | "
                             f"{r.bus_speed_without_stop_kmh:.1f} | {r.buses} | {'low data' if r.low_data else ''} |")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "system4_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def update(redo=False):
    WORK.joinpath("hours").mkdir(parents=True, exist_ok=True)
    files = completed_hours()
    if not files:
        print("No completed hour yet: an hour can be used once the clock has passed it.")
        return
    mark = fingerprint()
    todo = []
    for hour, path in files.items():
        record = WORK / "hours" / f"{hour:%Y%m%dT%HZ}.json"
        old = json.loads(record.read_text()) if record.exists() else {}
        earlier = (hour - timedelta(hours=1)) in files
        if redo or old.get("fingerprint") != mark or old.get("size") != path.stat().st_size \
                or old.get("had_earlier") != earlier:
            todo.append(hour)
    print(f"{len(files)} completed hours, {len(todo)} to process")
    world = Map()
    for hour in todo:
        started = time.time()
        found, info, candidates = process_hour(hour, files, world)
        info.update(fingerprint=mark, size=files[hour].stat().st_size, had_earlier=(hour - timedelta(hours=1)) in files,
                    seconds=round(time.time() - started))
        name = WORK / "hours" / f"{hour:%Y%m%dT%HZ}"
        found.to_parquet(name.with_suffix(".parquet"))
        name.with_suffix(".json").write_text(json.dumps(info, indent=1))
        print(f"{info['hour_utc']}h: {info['stats']} in {info['seconds']} s", flush=True)
        last = (candidates, hour)
    if todo:
        print(f"{previews(world, *last)} previews written to results/eta/previews/")

    names = [WORK / "hours" / f"{h:%Y%m%dT%HZ}" for h in files]
    infos = [json.loads(n.with_suffix(".json").read_text()) for n in names]
    tables = [t for n in names if len(t := pd.read_parquet(n.with_suffix(".parquet")))]
    table = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()
    summary = summarise(table, world.links) if len(table) else pd.DataFrame()
    usual = usual_speeds(table, world.links) if len(table) else pd.DataFrame()
    summary.to_parquet(WORK / "summary_15min.parquet")
    usual.to_parquet(WORK / "usual_speeds.parquet")
    report(world, table, infos, summary, usual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["update"])
    parser.add_argument("--redo", action="store_true", help="process every completed hour again")
    update(parser.parse_args().redo)
