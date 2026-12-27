"""System 4: the directed road network in metres, routes on it, and 300-500 m links."""
import heapq
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "eta.yaml").read_text(encoding="utf-8"))
CUTOFF_M = 1500  # longest route between two fixes that is searched


@dataclass
class Edge:
    u: int
    v: int
    line: LineString  # metres, pointing u -> v
    highway: str = "residential"
    name: str = ""
    level: str = ""  # "" on the ground; bridge / tunnel / layer otherwise

    def __post_init__(self):
        self.length = self.line.length

    def bearing(self, offset):
        a = self.line.interpolate(max(offset - 5, 0))
        b = self.line.interpolate(min(offset + 5, self.length))
        return math.degrees(math.atan2(b.x - a.x, b.y - a.y)) % 360


def turn(a, b):
    """Smallest angle between two bearings."""
    d = abs(a - b) % 360
    return min(d, 360 - d)


class Network:
    def __init__(self, edges):
        self.edges = list(edges)
        self.out, self.into = {}, {}
        for i, e in enumerate(self.edges):
            self.out.setdefault(e.u, []).append(i)
            self.into.setdefault(e.v, []).append(i)
        self.tree = STRtree([e.line for e in self.edges])
        self.ends = {(e.u, e.v) for e in self.edges}
        self.routes = {}  # start node -> (distance, previous edge)

    def reverse_of(self, i, j):
        a, b = self.edges[i], self.edges[j]
        return a.u == b.v and a.v == b.u

    def candidates(self, x, y, radius):
        """(edge, offset along it, distance from the fix, point on it) for every segment in range."""
        point = Point(x, y)
        out = []
        for i in self.tree.query(point, predicate="dwithin", distance=radius):
            line = self.edges[i].line
            offset = line.project(point)
            on = line.interpolate(offset)
            out.append((int(i), float(offset), point.distance(on), (on.x, on.y)))
        return sorted(out, key=lambda c: c[2])[:12]

    def search(self, start, cost=None):
        """Dijkstra from a node up to CUTOFF_M. `cost` changes edge weights (used to look for other routes)."""
        distance, previous, queue = {start: 0.0}, {}, [(0.0, start)]
        while queue:
            d, node = heapq.heappop(queue)
            if d > distance[node] or d > CUTOFF_M:
                continue
            for i in self.out.get(node, ()):
                edge = self.edges[i]
                new = d + (cost(i) if cost else edge.length)
                if new < distance.get(edge.v, math.inf):
                    distance[edge.v], previous[edge.v] = new, i
                    heapq.heappush(queue, (new, edge.v))
        return distance, previous

    @staticmethod
    def walk(previous, edges, start, end):
        path = []
        while end != start:
            i = previous[end]
            path.append(i)
            end = edges[i].u
        return path[::-1]

    def route(self, a, b, back_m):
        """(length, edges) driving from candidate a to candidate b, or None."""
        (i, x), (j, y) = a[:2], b[:2]
        if i == j and y >= x - back_m:
            return max(y - x, 0.0), [i]
        first, last = self.edges[i], self.edges[j]
        if first.v not in self.routes:
            self.routes[first.v] = self.search(first.v)
        distance, previous = self.routes[first.v]
        if last.u not in distance:
            return None
        return first.length - x + distance[last.u] + y, [i, *self.walk(previous, self.edges, first.v, last.u), j]

    def other_route(self, path, cfg):
        """Is there a clearly different way between the same two ends that is about as short?"""
        middle = path[1:-1]
        if not middle:
            return False
        chosen = set(middle)
        first, last = self.edges[path[0]], self.edges[path[-1]]
        length = lambda ids: sum(self.edges[i].length for i in ids)
        best = length(middle)
        raised = any(self.edges[i].level for i in middle)
        costs = [lambda i: self.edges[i].length * (1.5 if i in chosen else 1.0),
                 # look for the other level: push off the flyover taken, or pull onto one not taken
                 (lambda i: self.edges[i].length * (10 if i in chosen and self.edges[i].level else 1.0)) if raised
                 else (lambda i: self.edges[i].length * (0.5 if self.edges[i].level else 1.0))]
        for cost in costs:
            distance, previous = self.search(first.v, cost)
            if last.u not in distance:
                continue
            other = self.walk(previous, self.edges, first.v, last.u)
            if length(other) > best * cfg["alt_ratio"] + cfg["alt_extra_m"]:
                continue
            shared = length(chosen & set(other)) / best if best else 1.0
            if shared < cfg["alt_shared"] or any(self.edges[i].level for i in chosen ^ set(other)):
                return True
        return False


# ---- links ---------------------------------------------------------------

def same_road(a, b):
    return a.name == b.name if (a.name or b.name) else a.highway == b.highway


def carries_on(a, b):
    """Can b be joined to a in one link? Same level and same road; a stretch with no name mapped counts
    as the same road if it is the same class."""
    return a.level == b.level and (same_road(a, b) or (not (a.name and b.name) and a.highway == b.highway))


def straight_next(network, i, cfg):
    """The one segment that carries straight on along the same road, or None."""
    edge = network.edges[i]
    out_bearing = edge.bearing(edge.length)
    options = [(turn(out_bearing, network.edges[j].bearing(0)), j) for j in network.out.get(edge.v, ())
               if not network.reverse_of(i, j) and carries_on(edge, network.edges[j])]
    options = [o for o in options if o[0] <= cfg["straight_deg"]]
    return min(options)[1] if options else None


def major_junction(network, i, j, cfg):
    """Where segment i continues as j: does another major road meet there?"""
    node = network.edges[i].v
    for k in [*network.out.get(node, ()), *network.into.get(node, ())]:
        other = network.edges[k]
        if other.highway.split("_")[0] in cfg["major"] and not same_road(other, network.edges[i]) \
                and not other.highway.endswith("_link"):
            return True
    return False


def build_links(network, cfg=CFG["links"]):
    """Every segment belongs to exactly one link: a list of segments driven one after another."""
    best = {i: straight_next(network, i, cfg) for i in range(len(network.edges))}
    claims = {}
    for i, j in best.items():
        if j is not None:
            angle = turn(network.edges[i].bearing(network.edges[i].length), network.edges[j].bearing(0))
            claims[j] = min(claims.get(j, (999, i)), (angle, i))
    follow = {i: j for i, j in best.items() if j is not None and claims[j][1] == i}
    heads = set(range(len(network.edges))) - set(follow.values())

    links, seen = [], set()
    for start in [*sorted(heads), *range(len(network.edges))]:  # the second pass picks up closed loops
        chain, i = [], start
        while i is not None and i not in seen:
            seen.add(i)
            chain.append(i)
            i = follow.get(i)
        size = lambda ids: sum(network.edges[i].length for i in ids)
        pieces, current = [], []
        for k, i in enumerate(chain):  # first cut at major junctions
            current.append(i)
            if k + 1 < len(chain) and size(current) >= cfg["min_before_cut_m"] \
                    and major_junction(network, i, chain[k + 1], cfg):
                pieces.append(current)
                current = []
        if current:
            if pieces and size(current) < cfg["min_before_cut_m"] \
                    and size(pieces[-1] + current) <= cfg["target_max_m"]:
                pieces[-1] += current
            else:
                pieces.append(current)
        for piece in pieces:
            links += even_parts(network, piece, cfg["target_max_m"])
    return links


def even_parts(network, piece, longest):
    """Cut a long stretch between segments into parts of about equal length, none planned above `longest`."""
    ends = np.cumsum([network.edges[i].length for i in piece])
    count = math.ceil(ends[-1] / longest - 1e-9)
    cuts = sorted({int(np.abs(ends - ends[-1] * n / count).argmin()) + 1 for n in range(1, count)} - {len(piece)})
    return [piece[a:b] for a, b in zip([0, *cuts], [*cuts, len(piece)])]


# ---- loading the pilot map -----------------------------------------------

def from_graphml(path, projector):
    """projector(lons, lats) -> (x, y) in metres."""
    import osmnx as ox

    graph = ox.load_graphml(path)
    edges = []
    for u, v, data in graph.edges(data=True):
        shape = data.get("geometry") or LineString([(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in (u, v)])
        lon, lat = shape.xy
        x, y = projector(np.array(lon), np.array(lat))
        highway = str(data.get("highway", "")).strip("[]'").split("'")[0]
        level = "|".join(f"{t}={data[t]}" for t in ("bridge", "tunnel", "layer") if data.get(t))
        name = str(data.get("name") or data.get("ref") or "")
        edges.append(Edge(u, v, LineString(np.column_stack([x, y])), highway, name, level))
    return Network(edges)


def projector():
    from pyproj import Transformer

    forward = Transformer.from_crs("EPSG:4326", "EPSG:32643", always_xy=True)  # UTM 43N covers Delhi
    return forward.transform


def signal_points(project):
    """Traffic signals as mapped, from the OpenStreetMap download kept by roads.py."""
    found = {}
    for path in (ROOT / "data" / "osm_cache").glob("*.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        for element in content.get("elements", []) if isinstance(content, dict) else []:
            if element["type"] == "node" and element.get("tags", {}).get("highway") == "traffic_signals":
                found[element["id"]] = (element["lon"], element["lat"])
    if not found:
        return np.empty((0, 2))
    lon, lat = np.array(list(found.values())).T
    return np.column_stack(project(lon, lat))
