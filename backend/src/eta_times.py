"""System 4 stages 4 and 5: bus travel time per link, time likely spent at stops, and the 15-minute summary.

These are BUS speeds worked out from positions, never car or ambulance speeds.
"""
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point
from shapely.ops import linemerge

from eta_network import CFG


class Links:
    def __init__(self, network, links, stops=(), signals=()):
        """stops: (stop_id, x, y). signals: (x, y)."""
        cfg = CFG["times"]
        self.links = links
        self.of_edge = {i: (n, k) for n, link in enumerate(links) for k, i in enumerate(link)}
        self.length = [sum(network.edges[i].length for i in link) for link in links]
        self.line = [LineString([p for i in link for p in network.edges[i].line.coords]) for link in links]
        self.name = [network.edges[link[0]].name or f"unnamed {network.edges[link[0]].highway}" for link in links]
        self.stops = {}  # link -> [(stop_id, metres along it, beside a signal)]
        signals = np.asarray(signals).reshape(-1, 2)
        for stop_id, x, y in stops:
            point = Point(x, y)
            signal = len(signals) > 0 and np.hypot(*(signals - (x, y)).T).min() <= cfg["signal_near_m"]
            near = {self.of_edge[c[0]][0] for c in network.candidates(x, y, cfg["stop_near_m"])}
            for n in near:
                line = self.line[n]
                s = line.project(point)
                a, b = line.interpolate(max(s - 5, 0)), line.interpolate(min(s + 5, line.length))
                left = (b.x - a.x) * (y - a.y) - (b.y - a.y) * (x - a.x) > 0  # India drives on the left
                if left and point.distance(line) <= cfg["stop_near_m"]:
                    self.stops.setdefault(n, []).append((stop_id, s, bool(signal)))


def passing(s, times, x, leaving):
    """When the bus was at distance x: the last moment there if it is leaving, the first if arriving."""
    if leaving:
        j = int(np.searchsorted(s, x, "right")) - 1
        k = min(j + 1, len(s) - 1)
    else:
        k = int(np.searchsorted(s, x, "left"))
        j = max(k - 1, 0)
    if s[k] == s[j]:
        return float(times[j] if leaving else times[k])
    return float(times[j] + (x - s[j]) / (s[k] - s[j]) * (times[k] - times[j]))


def standing(run, times, t_in, t_out, within):
    """Were all the fixes from just before entry to just after exit this close together?"""
    if "xy" not in run:
        return False
    first = max(int(np.searchsorted(times, t_in, "right")) - 1, 0)
    last = int(np.searchsorted(times, t_out, "left"))
    points = np.array(run["xy"][first:last + 1])
    return bool(np.hypot(*(points[:, None] - points[None]).T).max() <= within)


def traversals(network, links, run, served, cfg=CFG["times"], dropped=None):
    """Every link the run drove from one end to the other. served: stop_ids of the bus's route, or None."""
    path, s, times = run["path"], np.array(run["s"]), np.array(run["times"], float)
    starts = np.concatenate([[0.0], np.cumsum([network.edges[i].length for i in path])])
    speeds = np.diff(s) / np.diff(times)
    moving = speeds[speeds >= cfg["slow_mps"]]
    typical = float(np.median(moving)) if len(moving) else None

    out, k = [], 0
    while k < len(path):
        n, position = links.of_edge[path[k]]
        link = links.links[n]
        size = len(link)
        if position != 0 or path[k:k + size] != link:
            k += 1
            continue
        begin, end = starts[k], starts[k + size]
        k += size
        if begin < s[0] or end > s[-1]:
            continue  # it was not seen both entering and leaving
        t_in = passing(s, times, begin, leaving=True)
        t_out = passing(s, times, end, leaving=False)
        if t_out <= t_in:
            continue
        why = "link under %d m" % cfg["min_link_m"] if links.length[n] < cfg["min_link_m"] else \
            "bus standing still" if standing(run, times, t_in, t_out, cfg["standing_m"]) else None
        if why:
            if dropped is not None:
                dropped.append((why, t_out))
            continue
        at_stops = [x for x in links.stops.get(n, []) if served is None or x[0] in served]
        dwell, flagged, by_signal = 0.0, False, False
        for j in range(len(s) - 1):
            t0, t1 = times[j], times[j + 1]
            overlap = min(t1, t_out) - max(t0, t_in)
            if overlap <= 0 or speeds[j] >= cfg["slow_mps"]:
                continue
            here = [signal for _, where, signal in at_stops
                    if s[j] - cfg["dwell_window_m"] <= begin + where <= s[j + 1] + cfg["dwell_window_m"]]
            if here:
                flagged, by_signal = True, by_signal or any(here)
                if typical:  # the time beyond what covering this distance would normally take
                    extra = max(t1 - t0 - (s[j + 1] - s[j]) / typical, 0.0)
                    dwell += extra * overlap / (t1 - t0)
        seconds = t_out - t_in
        without = max(seconds - dwell, links.length[n] / CFG["trips"]["max_speed_mps"])
        out.append({"link": n, "t_in": t_in, "t_out": t_out, "seconds": seconds, "seconds_without_stop": without,
                    "stop_time_flagged": flagged, "stop_beside_signal": by_signal})
    return out


def summarise(table, links, cfg=CFG["times"]):
    """table: traversals with bus and feed_delay_s. One row per link and time bin."""
    table = table.copy()
    length = table.link.map(lambda n: links.length[n])
    table["kmh"] = length / table.seconds * 3.6
    table["kmh_without_stop"] = length / table.seconds_without_stop * 3.6
    size = cfg["bin_min"] * 60
    table["bin_start"] = ((table.t_in + table.t_out) / 2 // size * size).astype("int64")
    out = table.groupby(["link", "bin_start"]).agg(
        bus_speed_kmh=("kmh", "median"), p25_kmh=("kmh", lambda v: v.quantile(.25)),
        p75_kmh=("kmh", lambda v: v.quantile(.75)), bus_speed_without_stop_kmh=("kmh_without_stop", "median"),
        buses=("bus", "nunique"), traversals=("bus", "size"), stop_flagged_share=("stop_time_flagged", "mean"),
        stop_beside_signal=("stop_beside_signal", "any"), newest=("t_out", "max"),
        feed_delay_s=("feed_delay_s", "median")).reset_index()
    out["age_at_bin_end_s"] = (out.bin_start + size - out.newest).clip(lower=0)
    out["low_data"] = out.buses < cfg["min_buses"]
    out["bin_start_utc"] = pd.to_datetime(out.bin_start, unit="s", utc=True)
    out["newest_utc"] = pd.to_datetime(out.newest.astype("int64"), unit="s", utc=True)
    out["link_name"] = out.link.map(lambda n: links.name[n])
    out["link_length_m"] = out.link.map(lambda n: round(links.length[n]))
    return out.drop(columns=["bin_start", "newest"])
