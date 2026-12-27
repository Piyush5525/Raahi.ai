"""Where a SIMULATED public alert belongs: a small area ahead of the ambulance, on the road it is really on.

Our estimated route is NOT used here, because the driver follows Google Maps. Only the last positions and the road
map are: which road and which way (`Ahead.look`), and how much of an area is new in this trip (`new_share`).
If the road or the direction is unclear the answer is None, and the caller waits for the next position.
"""
import math

from shapely.ops import substring

import arrival
from eta_network import turn
from route_map import ROUNDABOUT_NAME

GRID = [(x / 4, y / 4) for x in range(-4, 5) for y in range(-4, 5) if x * x + y * y <= 16]  # points inside a circle


def new_share(centre, radius, warned):
    """How much of a circle, 0 to 1, lies outside every (lat, lon) circle already warned in this trip."""
    near = [w for w in warned if arrival.metres(centre, w) < 2 * radius]
    if not near:
        return 1.0
    wide = arrival.M_PER_DEG * math.cos(math.radians(centre[0]))
    points = [(centre[0] + y * radius / arrival.M_PER_DEG, centre[1] + x * radius / wide) for x, y in GRID]
    return sum(all(arrival.metres(p, w) > radius for w in near) for p in points) / len(points)


class Ahead:
    def __init__(self, env, rule):
        self.env, self.rule = env, rule

    def look(self, track, area=None):
        """track: [(lat, lon)], newest first. area: the centre of the running area, to move on from smoothly.
        Returns (lat, lon, road name or None), or None while the road or direction is unclear."""
        rule, router = self.rule, self.env.engine.router
        before = next((p for p in track if arrival.metres(track[0], p) >= rule["min_move_m"]), None) if track else None
        if before is None:  # it has not moved enough to say which way it goes
            return None
        ways = self._ways(router.net, self.env.xy(*track[0]), self.env.xy(*before))
        if not ways:
            return None
        found = [self._centre(router, edge, offset, area) for score, edge, offset in ways if score <= ways[0][0] + rule["doubt_m"]]
        first = found[0]
        if any(arrival.metres(first[:2], other[:2]) > rule["radius_m"] for other in found[1:]):
            return None  # at a junction, or on one of two roads that lead to different places
        return first

    def _ways(self, net, here, before):
        """The road pieces it may be on, driven in their own direction, the most likely first: [(misfit, edge, metres along)]."""
        reach = self.rule["road_m"]
        starts, straight, out = net.candidates(*before, reach), math.dist(here, before), []
        for now in net.candidates(*here, reach):
            best = None
            for start in starts:
                found = net.route(start, now, 0)
                if found and found[0] <= straight * 1.5 + 60:  # driven the other way round, it would be a long way
                    misfit = now[2] + start[2] + abs(found[0] - straight)
                    best = misfit if best is None else min(best, misfit)
            if best is not None:
                out.append((best, now[0], now[1]))
        return sorted(out)

    def _centre(self, router, edge, offset, area):
        """The farthest point ahead that still touches the running area. With none, or after a turn, start near the ambulance
        and move outwards."""
        rule = self.rule
        path, roads = self._road(router, edge, offset)
        spots = []
        for ahead in range(rule["ahead_m"], rule["near_m"] - 1, -50):
            x, y, name = self._at(path, roads, ahead)
            spots.append((*self.env.latlon(x, y), name or None))
        if area:
            for spot in spots:
                if arrival.metres(spot[:2], area) <= 2 * rule["radius_m"]:
                    return spot
        return spots[-1]

    def _road(self, router, edge, offset):
        """The road it is on, followed ahead until it ends or it is not clear which road goes on:
        ([((x, y), (x, y), metres)], names beside them)."""
        net, left, seen = router.net, self.rule["ahead_m"], set()
        pieces, names, name = [], [], ""
        while edge is not None and edge not in seen and left > 0:
            seen.add(edge)
            e = net.edges[edge]
            if e.name and not ROUNDABOUT_NAME.match(e.name):  # else the last real name: "Rotary 14" tells nobody anything
                name = e.name
            points = list(substring(e.line, min(offset, e.length), e.length).coords)  # one point if it is at the very end
            points = points if len(points) > 1 else points * 2
            for a, b in zip(points, points[1:]):
                pieces.append((a, b, math.dist(a, b)))
                names.append(name)
            left -= e.length - offset
            edge, offset = self._next(router, edge), 0
        return pieces, names

    @staticmethod
    def _next(router, i):
        """The road that carries on: the same name first, else the one nearly straight ahead. None if there is no such road."""
        net, edge = router.net, router.net.edges[i]
        out = edge.bearing(edge.length)
        ways = [(turn(out, net.edges[j].bearing(0)), j) for j in net.out.get(edge.v, ())
                if not net.reverse_of(i, j) and j not in router.unusable]
        same = [w for w in ways if edge.name and net.edges[w[1]].name == edge.name and w[0] <= 60]
        straight = [w for w in ways if w[0] <= 35]
        return min(same or straight, default=(0, None))[1]

    @staticmethod
    def _at(pieces, names, ahead):
        for (a, b, long), name in zip(pieces, names):
            if ahead <= long and long:
                part = ahead / long
                return a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part, name
            ahead -= long
        return *pieces[-1][1], names[-1]

