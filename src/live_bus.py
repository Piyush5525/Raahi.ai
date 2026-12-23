"""BUS speeds of the last 15 minutes, from the recorder's small rolling file. No request is made to the feed.

The file is read into memory in one go: holding it open would stop the recorder from replacing it on Windows.
"""
import io
from datetime import datetime, timedelta, timezone

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import eta_match
from eta_network import CFG
from eta_times import traversals
from route_engine import Speed

WINDOW = timedelta(minutes=15)


def read(path):
    """The rolling file as a table, or None if there is none or it cannot be read just now."""
    try:
        return pq.read_table(io.BytesIO(path.read_bytes()))
    except (OSError, pa.ArrowException):
        return None


def speeds_from(rows, network, links, now, served=None):
    """link -> (Speed, when its newest bus left it). rows: bus, route_id, trip_id, x, y, t, age_s.
    A bus is matched to a road by position and direction together; an unclear match is left out (eta_match)."""
    by_bus = {}
    for row in rows:
        by_bus.setdefault(row["bus"], []).append(row)
    found, end = {}, now.timestamp()
    for bus, group in sorted(by_bus.items()):
        for trip in eta_match.split_trips(sorted(group, key=lambda r: r["t"]))[0]:
            runs, _ = eta_match.match(network, [(r["t"], r["x"], r["y"]) for r in trip])
            for run in runs:
                for x in traversals(network, links, run, (served or {}).get(trip[0]["route_id"])):
                    if end - WINDOW.total_seconds() < x["t_out"] <= end:
                        found.setdefault(x["link"], []).append((bus, x))
    out = {}
    for link, seen in found.items():
        if len({bus for bus, _ in seen}) < CFG["times"]["min_buses"]:
            continue
        kmh = np.array([links.length[link] / x["seconds_without_stop"] * 3.6 for _, x in seen])
        low, mid, high = np.percentile(kmh, (25, 50, 75))
        newest = max(x["t_out"] for _, x in seen)
        out[link] = (Speed(float(mid), float(low), float(high), "a recent bus"),
                     datetime.fromtimestamp(newest, timezone.utc))
    return out


class RecentBuses:
    """Segment speeds from the rolling file, for the running app."""

    def __init__(self, path):
        self.path, self.world = path, None

    def __call__(self, now):
        table = read(self.path)
        if table is None or table.num_rows == 0:
            return {}
        import system4

        if self.world is None:
            self.world = system4.Map()
        rows = table.to_pylist()
        x, y = self.world.project(np.array([r["lon"] for r in rows]), np.array([r["lat"] for r in rows]))
        for row, east, north in zip(rows, x, y):
            row.update(x=float(east), y=float(north), t=row["position_time"].timestamp() if row["position_time"]
                       else row["fetched_time"].timestamp(),
                       age_s=(row["fetched_time"] - (row["position_time"] or row["fetched_time"])).total_seconds())
        found = speeds_from(rows, self.world.network, self.world.links, now, self.world.route_stops)
        return {i: value for link, value in found.items() for i in self.world.links.links[link]}
