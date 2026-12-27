"""BUS speeds of the last 30 minutes, from the recorder's files. No request is made to the feed.

The recorder's small rolling file holds 20 minutes, so the app keeps what it has seen for longer itself. Just after
it starts, the older part comes from hourly files that are finished. The hourly file being written is never opened,
and each file is read into memory in one go: holding one open would stop the recorder from replacing it on Windows.
"""
import io
import multiprocessing
import multiprocessing.connection
import signal
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import eta_match
from eta_network import CFG
from eta_times import traversals
from route_engine import Speed

WINDOW = timedelta(minutes=30)
KEEP = WINDOW + timedelta(minutes=15)  # a pass at the start of the window needs the positions before it
SETTLED = timedelta(minutes=1)  # this long after its hour ended, an hourly file is no longer written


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
    """Segment speeds from the recorder's files, for the running app."""

    def __init__(self, path):
        self.path, self.world = path, None
        self.kept, self.loaded = {}, set()  # rows seen, and the finished hourly files already read

    def _add(self, table):
        for row in [] if table is None else table.to_pylist():
            self.kept[row["bus"], row["position_time"], row["fetched_time"], row["lat"], row["lon"]] = row

    def gather(self, now):
        """Every row of the last KEEP, each once, as fresh copies."""
        for back in range(2, -1, -1):
            start = (now - timedelta(hours=back)).replace(minute=0, second=0, microsecond=0)
            path = self.path.parent / f"buses_{start:%Y%m%dT%HZ}.parquet"
            ended = start + timedelta(hours=1)
            if path.name not in self.loaded and now - KEEP < ended <= now - SETTLED and path.exists():
                table = read(path)
                if table is not None:
                    self.loaded.add(path.name)
                    self._add(table)
        self._add(read(self.path))
        self.kept = {k: r for k, r in self.kept.items() if r["fetched_time"] >= now - KEEP}
        return [dict(r) for r in self.kept.values()]

    def __call__(self, now):
        rows = self.gather(now)
        if not rows:
            return {}
        import system4

        if self.world is None:
            self.world = system4.Map()
        x, y = self.world.project(np.array([r["lon"] for r in rows]), np.array([r["lat"] for r in rows]))
        for row, east, north in zip(rows, x, y):
            row.update(x=float(east), y=float(north), t=row["position_time"].timestamp() if row["position_time"]
                       else row["fetched_time"].timestamp(),
                       age_s=(row["fetched_time"] - (row["position_time"] or row["fetched_time"])).total_seconds())
        found = speeds_from(rows, self.world.network, self.world.links, now, self.world.route_stops)
        return {i: value for link, value in found.items() for i in self.world.links.links[link]}


def work(path, out, every_s):
    """A process of its own, because matching the buses takes half a minute of full processor time, and inside the server
    every user would wait for it. Sends the speeds, or None after a failure. Ends when the server does, however that ended."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is for the server
    buses, server = RecentBuses(path), multiprocessing.parent_process()
    while server.is_alive():
        try:
            found = buses(datetime.now(timezone.utc))
        except Exception as error:  # routing carries on with the base speeds
            found = None
            print(f"live bus speeds: {type(error).__name__}", flush=True)
        try:
            out.send(found)
        except OSError:
            return
        multiprocessing.connection.wait([server.sentinel], timeout=every_s)


def watch(path, use, every_s=60, patience_s=300, work=work):
    """Runs for ever. Calls use({edge: (Speed, newest bus)}) after each round, with {} when there is nothing to trust."""
    start = multiprocessing.get_context("spawn")
    while True:
        here, there = start.Pipe(duplex=False)
        worker = start.Process(target=work, args=(path, there, every_s), daemon=True, name="bus speeds")
        worker.start()
        there.close()  # so that the worker's end is the only one, and its death is noticed
        try:
            while here.poll(patience_s):
                use(here.recv() or {})
        except (EOFError, OSError):
            pass
        use({})
        worker.kill()
        time.sleep(every_s)
        print("live bus speeds: the worker had stopped, starting it again", flush=True)
