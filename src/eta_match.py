"""System 4 stages 1 and 2: positions -> trips -> a connected path on the directed map.

A whole trip is matched at once (hidden Markov model). Anything unclear is left unmatched, with a reason.
A fix is (time in seconds, x, y in metres).
"""
import math
from collections import Counter

import numpy as np

from eta_network import CFG, turn

NO_ROAD = "no road within range"
NO_PATH = "no connected path between fixes"
UNSURE_LEVEL = "flyover / tunnel or road below unclear"
UNSURE_PLACE = "road or direction unclear"
TWO_ROUTES = "more than one route between fixes"


def logsumexp(x, axis=None):
    x = np.asarray(x)
    return np.logaddexp.reduce(x.ravel()) if axis is None else np.logaddexp.reduce(x, axis=axis)


def split_trips(rows, cfg=CFG["trips"]):
    """rows: dicts of one bus's fixes with t, x, y, age_s, trip_id. Returns (trips, why things were cut)."""
    trips, current, why = [], [], Counter()
    last_time = None
    for row in sorted(rows, key=lambda r: r["t"]):
        if row["age_s"] > cfg["stale_s"]:
            why["stale fix dropped"] += 1
            continue
        if last_time is not None and row["t"] <= last_time:
            why["same time dropped"] += 1
            continue
        if current:
            before = current[-1]
            gap = row["t"] - before["t"]
            reason = "long gap" if gap > cfg["max_gap_s"] else \
                "impossible jump" if math.hypot(row["x"] - before["x"], row["y"] - before["y"]) / gap > \
                cfg["max_speed_mps"] else "trip changed" if row["trip_id"] != before["trip_id"] else None
            if reason:
                why[f"split: {reason}"] += 1
                trips.append(current)
                current = []
        current.append(row)
        last_time = row["t"]
    trips.append(current)
    why["too short"] += sum(0 < len(t) < cfg["min_points"] for t in trips)
    return [t for t in trips if len(t) >= cfg["min_points"]], why


def transitions(network, fixes, cands, k, cfg):
    """Log probability and route for each candidate pair from fix k to k+1."""
    (t0, x0, y0), (t1, x1, y1) = fixes[k], fixes[k + 1]
    straight = math.hypot(x1 - x0, y1 - y0)
    limit = CFG["trips"]["max_speed_mps"] * (t1 - t0) + 100
    scores = np.full((len(cands[k]), len(cands[k + 1])), -np.inf)
    routes = {}
    for a, first in enumerate(cands[k]):
        for b, second in enumerate(cands[k + 1]):
            found = network.route(first, second, cfg["back_m"])
            if found is None or found[0] > limit:
                continue
            length, path = found
            uturns = sum(network.reverse_of(i, j) for i, j in zip(path, path[1:]))
            scores[a, b] = -(abs(length - straight) + cfg["uturn_penalty_m"] * uturns) / cfg["beta_m"]
            routes[a, b] = (length, path)
    return scores, routes


def decode(emissions, steps):
    """Most likely candidate per fix (Viterbi) and the chance of every candidate (forward-backward)."""
    n = len(emissions)
    forward, best, back = [emissions[0]], emissions[0], []
    for k in range(1, n):
        forward.append(logsumexp(forward[-1][:, None] + steps[k - 1], axis=0) + emissions[k])
        total = best[:, None] + steps[k - 1]
        back.append(total.argmax(axis=0))
        best = total.max(axis=0) + emissions[k]
    backward = [np.zeros(len(e)) for e in emissions]
    for k in range(n - 2, -1, -1):
        backward[k] = logsumexp(steps[k] + (emissions[k + 1] + backward[k + 1])[None, :], axis=1)
    chosen = [int(best.argmax())]
    for pointers in reversed(back):
        chosen.append(int(pointers[chosen[-1]]))
    chosen.reverse()
    chances = []
    for f, b in zip(forward, backward):
        joint = f + b
        chances.append(np.exp(joint - logsumexp(joint)))
    return chosen, chances


def doubt(network, cands, chances, pick, cfg):
    """None if the fix's place, direction and level are clear, else why not."""
    edge, offset, _, at = cands[pick]
    mine = network.edges[edge]
    bearing = mine.bearing(offset)
    same_place = sum(p for (i, x, _, on), p in zip(cands, chances)
                     if math.hypot(on[0] - at[0], on[1] - at[1]) <= 25 and network.edges[i].level == mine.level
                     and turn(network.edges[i].bearing(x), bearing) <= 45)
    levels = {network.edges[c[0]].level for c in cands}
    if len(levels) > 1 and sum(p for c, p in zip(cands, chances)
                               if network.edges[c[0]].level == mine.level) < cfg["level_prob"]:
        return UNSURE_LEVEL
    return None if same_place >= cfg["clear_prob"] else UNSURE_PLACE


def match(network, fixes, cfg=CFG["match"]):
    """(runs, reasons). A run is a connected matched stretch: {path, times, s} with s = metres along path
    at each of its fixes. reasons has one entry per step between fixes: None when matched."""
    cands = [network.candidates(x, y, cfg["radius_m"]) for _, x, y in fixes]
    reasons = [None] * (len(fixes) - 1)
    runs, start = [], 0
    while start < len(fixes):
        if not cands[start]:
            if start < len(reasons):
                reasons[start] = NO_ROAD
            start += 1
            continue
        end, steps, routes = start, [], []
        reachable = np.ones(len(cands[start]), bool)  # candidates the chain so far can actually arrive at
        while end + 1 < len(fixes) and cands[end + 1]:
            scores, found = transitions(network, fixes, cands, end, cfg)
            onward = np.isfinite(scores[reachable]).any(axis=0)
            if not onward.any():
                break
            reachable = onward
            steps.append(scores)
            routes.append(found)
            end += 1
        if end < len(reasons):  # why the chain stopped here
            reasons[end] = NO_ROAD if not cands[end + 1] else NO_PATH
        if end > start:
            emissions = [np.array([-0.5 * (c[2] / cfg["sigma_m"]) ** 2 for c in cands[k]])
                         for k in range(start, end + 1)]
            runs += matched_runs(network, fixes, cands, start, emissions, steps, routes, reasons, cfg)
        start = end + 1
    return runs, reasons


def matched_runs(network, fixes, cands, start, emissions, steps, routes, reasons, cfg):
    """Keep only the steps of the decoded path that are clear."""
    chosen, chances = decode(emissions, steps)
    doubts = [doubt(network, cands[start + k], chances[k], chosen[k], cfg) for k in range(len(chosen))]
    runs, run = [], None
    for k in range(len(steps)):
        key = (chosen[k], chosen[k + 1])
        why = doubts[k] or doubts[k + 1]
        if why is None and key not in routes[k]:
            why = NO_PATH
        if why is None and network.other_route(routes[k][key][1], cfg):
            why = TWO_ROUTES
        reasons[start + k] = why
        if why:
            run = None
            continue
        path = routes[k][key][1]
        if run is None:
            run = {"path": [path[0]], "times": [fixes[start + k][0]], "s": [cands[start + k][chosen[k]][1]],
                   "base": 0.0,
                   "xy": [fixes[start + k][1:]]}
            runs.append(run)
        for i in path[1:]:
            run["base"] += network.edges[run["path"][-1]].length
            run["path"].append(i)
        run["times"].append(fixes[start + k + 1][0])
        run["xy"].append(fixes[start + k + 1][1:])
        run["s"].append(max(run["base"] + cands[start + k + 1][chosen[k + 1]][1], run["s"][-1]))
    return runs
