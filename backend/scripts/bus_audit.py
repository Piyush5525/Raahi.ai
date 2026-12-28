"""Audit of the recorded Delhi bus positions for the Gurugram work. Only reads the recordings; no training, no requests.

    python backend/scripts/bus_audit.py      # prints the numbers (JSON) and draws backend/results/v1/bus_coverage.png

Needs backend/data/gurugram/boundary.geojson (OpenStreetMap relations 10398244 and 3577685).
"""
import io
import json
import zipfile
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from shapely.geometry import shape

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BACK = Path(__file__).resolve().parent.parent
BUS, GG = BACK / "data" / "delhi_bus", BACK / "data" / "gurugram"
UTM = Transformer.from_crs(4326, 32643, always_xy=True)
IST = pd.Timedelta(minutes=330)
GAP_S, STEP_S, TOO_FAST, STILL_M, STOP_M = 90, (8, 60), 100 / 3.6, 15, 40


def metres(shapes):
    return shapely.transform(shapes, lambda c: np.column_stack(UTM.transform(c[:, 0], c[:, 1])))


def read():
    files = sorted((BUS / "live").glob("buses_*.parquet"))
    return files, pd.concat([pd.read_parquet(f).assign(file=f.name) for f in files], ignore_index=True)


def basics(files, d):
    log = [json.loads(x) for x in (BUS / "live" / "recorder.log").read_text(encoding="utf8").splitlines() if x.startswith("{")]
    polls = pd.Series(pd.to_datetime([x["time"] for x in log if x["what"] == "poll"]))
    between = polls.diff().dt.total_seconds()
    gaps = between[between > GAP_S]
    late = (d.fetched_time - d.position_time).dt.total_seconds()
    day = (d.fetched_time + IST).dt.date.astype(str)
    buses = d.groupby(day).bus.agg(set)
    return {
        "files": len(files), "records": len(d), "saved according to the log": sum(x.get("saved", 0) for x in log if x["what"] == "poll"),
        "vehicles": d.bus.nunique(), "routes": d.route_id.nunique(), "trips": d.trip_id.nunique(),
        "first position": str(d.position_time.min()), "last position": str(d.position_time.max()),
        "first request": str(polls.min()), "last request": str(polls.max()),
        "hours from first to last": round((polls.max() - polls.min()).total_seconds() / 3600, 1),
        "hours really recorded": round(between[between <= GAP_S].sum() / 3600, 1), "requests": len(polls), "failed requests": sum(x["what"] == "error" for x in log),
        "gaps over 90 s": [[str((polls[i - 1] + IST).strftime("%d %b %H:%M")), str((polls[i] + IST).strftime("%d %b %H:%M")), round(s / 60, 1)] for i, s in gaps.items()],
        "same bus, time and place": int(d.duplicated(["bus", "position_time", "lat", "lon"]).sum()),
        "same bus and time": int(d.duplicated(["bus", "position_time"]).sum()),
        "missing": {k: int(d[k].isna().sum() + ((d[k] == "").sum() if d[k].dtype.kind not in "fM" and "time" not in k else 0)) for k in d.columns if k != "file"},
        "coordinates impossible or zero": int(((d.lat.abs() > 90) | (d.lon.abs() > 180) | (d.lat == 0) | (d.lon == 0) | ~np.isfinite(d.lat) | ~np.isfinite(d.lon)).sum()),
        "position from the future (over 5 s)": int((late < -5).sum()), "position older than 5 min": int((late > 300).sum()), "age of a position, median s": float(late.median()),
        "lat": [float(d.lat.min()), float(d.lat.max())], "lon": [float(d.lon.min()), float(d.lon.max())],
        "records by day": day.value_counts().sort_index().to_dict(), "vehicles by day": {k: len(v) for k, v in buses.items()},
        "vehicles of 27 Dec seen on 24 Dec": len(buses.get("2026-12-27", set()) & buses.get("2026-12-24", set())),
        "days with each hour (IST)": pd.DataFrame({"h": (d.fetched_time + IST).dt.hour, "d": day}).drop_duplicates().groupby("h").size().to_dict(),
        "outside the circle, not saved, last session": json.loads((BUS / "live" / "status.json").read_text())["outside"]}


def place(d):
    areas = {f["properties"]["relation"]: shape(f["geometry"]) for f in json.loads((GG / "boundary.geojson").read_text(encoding="utf8"))["features"]}
    city, district = areas[10398244], areas[3577685]
    inside = shapely.contains_xy(city, d.lon.to_numpy(), d.lat.to_numpy())
    metric = metres(city)
    x, y = UTM.transform(d.lon.to_numpy(), d.lat.to_numpy())
    roads = [f for f in json.loads((GG / "map_roads.geojson").read_text(encoding="utf8"))["features"]]
    lines = metres(np.array([shape(f["geometry"]) for f in roads]))
    kinds = np.array([f["properties"].get("kind", "") for f in roads])
    main = np.isin(kinds, ["motorway", "trunk", "primary", "secondary", "tertiary"])
    parts = shapely.intersection(lines, metric)
    tree = shapely.STRtree(shapely.points(x, y))
    near = np.zeros(len(lines), bool)
    near[np.unique(tree.query(parts, predicate="dwithin", distance=25)[0])] = True
    out = {"inside the city": int(inside.sum()), "outside the city": int((~inside).sum()), "percent usable": 100 * float(inside.mean()),
           "inside the whole district": int(shapely.contains_xy(district, d.lon.to_numpy(), d.lat.to_numpy()).sum()),
           "vehicles inside": int(d.bus[inside].nunique()),
           "nearest record to the city, km": round(float(shapely.distance(shapely.points(x, y), metric).min()) / 1000, 2),
           "km of road in the city": round(float(shapely.length(parts).sum()) / 1000), "km with a record within 25 m": round(float(shapely.length(parts[near]).sum()) / 1000, 1),
           "km of main road in the city": round(float(shapely.length(parts[main]).sum()) / 1000)}
    # what Delhi's own timetable has in Gurugram: could a wider recording help?
    with zipfile.ZipFile(BUS / "delhi_buses_static_gtfs_v1.zip") as z:
        table = lambda name, **k: pd.read_csv(io.BytesIO(z.read(name)), dtype=str, **k)  # noqa: E731
        stops, trips = table("stops.txt"), table("trips.txt")
        s = table("shapes.txt", usecols=["shape_id", "shape_pt_lat", "shape_pt_lon"])
    sx, sy = stops.stop_lon.astype(float).to_numpy(), stops.stop_lat.astype(float).to_numpy()
    s["in"] = shapely.contains_xy(city, s.shape_pt_lon.astype(float).to_numpy(), s.shape_pt_lat.astype(float).to_numpy())
    there = s[s["in"]]
    shapes = set(there.shape_id)
    routes = set(trips.route_id[trips.shape_id.isin(shapes)])
    px, py = UTM.transform(there.shape_pt_lon.astype(float).to_numpy(), there.shape_pt_lat.astype(float).to_numpy())
    covered = np.zeros(len(lines), bool)
    if len(px):
        covered[np.unique(shapely.STRtree(shapely.points(px, py)).query(parts, predicate="dwithin", distance=25)[0])] = True
    out["Delhi timetable"] = {"stops inside the city": int(shapely.contains_xy(city, sx, sy).sum()), "routes that enter the city": len(routes),
                              "of these recorded near AIIMS": len(routes & set(d.route_id)), "trips a day": int(trips.shape_id.isin(shapes).sum()),
                              "km of main road within 25 m of such a route": round(float(shapely.length(parts[covered & main]).sum()) / 1000, 1)}
    return out, city, district, (sx, sy), there


def speeds(d, stops):
    """Delhi only. Speed from movement between two positions of one bus, straight line, so a little too low."""
    d = d.drop_duplicates(["bus", "position_time"]).sort_values(["bus", "position_time"]).reset_index(drop=True)
    x, y = UTM.transform(d.lon.to_numpy(), d.lat.to_numpy())
    same = (d.bus == d.bus.shift()) & (d.trip_id == d.trip_id.shift())
    dt = d.position_time.diff().dt.total_seconds().where(same)
    m = pd.Series(np.hypot(np.diff(x, prepend=np.nan), np.diff(y, prepend=np.nan))).where(same)
    usable = dt.between(*STEP_S)
    v = m / dt
    good = usable & (v <= TOO_FAST)
    sx, sy = UTM.transform(*stops)
    tree = shapely.STRtree(shapely.points(sx, sy))
    at_stop = np.zeros(len(d), bool)
    at_stop[np.unique(tree.query(shapely.points(x, y), predicate="dwithin", distance=STOP_M)[0])] = True
    still = good & (m < STILL_M)
    dwell = still & at_stop
    moving = good & ~still
    # how far does a standing bus seem to move? steps of three still positions in a row
    rest = still & still.shift(-1, fill_value=False) & still.shift(1, fill_value=False)
    kmh = lambda q: round(float(m[q].sum() / dt[q].sum() * 3.6), 1)  # noqa: E731
    hour = (d.position_time + IST).dt.hour
    table = {int(h): [int(q.sum()), kmh(q), kmh(q & ~dwell), kmh(q & moving), round(100 * float(still[q].mean()))]
             for h in range(24) if (q := good & (hour == h)).sum() > 200}
    near = good & dt.between(8, 20)
    return {"steps": int(same.sum()), "steps of 8 to 60 s": int(usable.sum()), "median step s": float(dt.median()),
            "impossible jumps (over 100 km/h)": int((usable & ~good).sum()), "still steps %": round(100 * float(still.sum() / good.sum()), 1),
            "of these at a bus stop %": round(100 * float(dwell.sum() / still.sum()), 1), "apparent movement of a standing bus, median and 90% m": [round(float(m[rest].median()), 1), round(float(m[rest].quantile(.9)), 1)],
            "km/h all": kmh(good), "km/h without stops at bus stops": kmh(good & ~dwell), "km/h only while moving": kmh(moving),
            "correlation of the feed's speed field with movement": round(float(d.speed_mps[near].corr(v[near])), 2),
            "feed's speed field, median, while still": round(float(d.speed_mps[near & still].median()), 1), "while moving over 8 m/s": round(float(d.speed_mps[near & (v > 8)].median()), 1),
            "by hour (IST): steps, km/h all, without stop dwell, moving, still %": table}


def picture(d, city, district, there):
    fig, ax = plt.subplots(figsize=(10, 8.5), dpi=120)
    for area, colour, name in ((district, "#8a94a6", "Gurugram district"), (city, "#0b6e3f", "Gurugram city (OSM level 6)")):
        ax.fill(*area.exterior.xy, facecolor=colour, alpha=.12)
        ax.plot(*area.exterior.xy, color=colour, lw=1.8, label=name)
    ax.scatter(there.shape_pt_lon.astype(float), there.shape_pt_lat.astype(float), s=1.5, color="#8a4b00", label="Delhi bus routes inside the city: planned, NOT recorded")
    h = ax.hexbin(d.lon, d.lat, gridsize=45, bins="log", mincnt=1, cmap="Blues")
    fig.colorbar(h, ax=ax, label="recorded positions in a cell (log scale)", shrink=.7)
    ax.annotate(f"all {len(d):,} records\n(5 km around AIIMS, Delhi)", (77.21, 28.612), (77.10, 28.66), arrowprops={"arrowstyle": "->"}, fontsize=10)
    ax.set(xlim=(76.84, 77.30), ylim=(28.30, 28.70), xlabel="longitude", ylabel="latitude", title="Recorded bus positions and Gurugram")
    ax.set_aspect(1 / np.cos(np.radians(28.5)))
    ax.legend(loc="lower right", markerscale=6, fontsize=9)
    fig.text(.01, .01, "Bus data: Delhi Transport Stack (DTC, DIMTS). Boundaries © OpenStreetMap contributors, ODbL.", fontsize=8)
    fig.savefig(BACK / "results" / "v1" / "bus_coverage.png", bbox_inches="tight")


if __name__ == "__main__":
    files, d = read()
    where, city, district, stops, there = place(d)
    print(json.dumps({"basics": basics(files, d), "place": where, "Delhi speeds, method only": speeds(d, stops)}, indent=1, ensure_ascii=False, default=str))
    picture(d, city, district, there)
