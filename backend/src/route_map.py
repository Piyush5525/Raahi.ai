"""The routing engine on the real pilot map: turn restrictions, barriers, speeds, hospitals, System 2 and 5.

Map data (c) OpenStreetMap contributors (ODbL). Bus speeds come from Delhi Transport Stack data (System 4).
    python backend/src/route_map.py fetch      # turn restrictions and hospitals from OpenStreetMap
    python backend/src/route_map.py hospitals
"""
import ast
import json
import re
import time
import math
import sys
from collections import Counter
from dataclasses import replace
from datetime import timedelta

import numpy as np
import pandas as pd
from shapely.geometry import Point

import system4
from eta_network import ROOT, build_links, from_graphml, projector, turn
from incidents import BEARING
from roads import PILOT
from route_engine import CFG, CLEAR, CLOSED, PARTIAL, WARNING, Engine, Gate, Router, Speed, Update

DATA = ROOT / "data" / "route"
OUT = ROOT / "results" / "route"
HOSPITAL_NOTE = "From OpenStreetMap only: this says nothing about beds, an emergency department or readiness."
IST = timedelta(hours=5, minutes=30)


def one_name(name):
    """The first of several spellings. The map file writes them as a list in text."""
    return str(ast.literal_eval(name)[0]) if name.startswith("[") else name


def landmark_query(lat, lon, radius):
    """Named places a person would know, for telling gates apart."""
    kinds = ("amenity", "tourism", "leisure", "office", "shop", "historic", "railway", "place")
    parts = "".join(f'nwr["name"]["{k}"](around:{radius + 300},{lat},{lon});' for k in kinds)
    return f"({parts});out center tags;"


def fetch(wait_s=20, tries=4, landmarks=False):
    import requests

    lat, lon, radius = PILOT["centre"]["lat"], PILOT["centre"]["lon"], PILOT["radius_m"]
    queries = {"restrictions": f'relation["type"="restriction"](around:{radius + 500},{lat},{lon});out body;',
               "hospitals": f'nwr["amenity"="hospital"](around:{radius},{lat},{lon});out center tags;'}
    if landmarks:
        queries = {"landmarks": landmark_query(lat, lon, radius)}
    DATA.mkdir(parents=True, exist_ok=True)
    for name, query in queries.items():
        for attempt in range(1, tries + 1):  # the public OpenStreetMap server is often busy
            reply = requests.post("https://overpass-api.de/api/interpreter",
                                  data={"data": "[out:json][timeout:120];" + query},
                                  headers={"User-Agent": "routing-research-client"}, timeout=180)
            if reply.status_code not in (429, 502, 503, 504):
                break
            if attempt == tries:
                raise SystemExit(f"The OpenStreetMap server is busy ({reply.status_code}). Run this again later.")
            print(f"server busy ({reply.status_code}), trying again in {wait_s * attempt} s", flush=True)
            time.sleep(wait_s * attempt)
        reply.raise_for_status()
        (DATA / f"{name}.json").write_text(reply.text, encoding="utf-8")
        print(name, len(reply.json()["elements"]))


def key(lon, lat):
    return round(float(lon), 7), round(float(lat), 7)


def raw_map():
    """Nodes and ways as mapped, from the download kept by roads.py."""
    nodes, ways = {}, {}
    for path in (ROOT / "data" / "osm_cache").glob("*.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        for element in content.get("elements", []) if isinstance(content, dict) else []:
            if element["type"] == "node":
                nodes[element["id"]] = element
            elif element["type"] == "way":
                ways[element["id"]] = element
    return nodes, ways


def restricted(tags):
    """Whether a gate's tags keep cars out. The most specific tag that is present decides."""
    access = next((tags[k] for k in ("motorcar", "motor_vehicle", "vehicle", "access") if k in tags), None)
    return access in CFG["no_access"]


LANDMARK_M, ROAD_M = 150, 300
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def gate_labels(gates, landmarks, roads):
    """"Gate on <road>, near <place>" for each (road, xy, own name). Only mapped names are used.
    landmarks: (name, xy). roads: (name, line)."""
    labels, references = [], []
    for road, xy, own in gates:
        name = "Gate" if not own else own if "gate" in own.lower() else f"Gate ({own})"
        base = f"{name} on {road or 'an unnamed road'}"
        place = min(((math.dist(xy, p), n, p) for n, p in landmarks), default=None)
        reference = (place[1], place[2]) if place and place[0] <= LANDMARK_M else None
        if reference is None:
            point = Point(xy)
            near = min(((line.distance(point), n, line) for n, line in roads if n != road),
                       key=lambda item: item[:2], default=None)
            if near and near[0] <= ROAD_M:
                spot = near[2].interpolate(near[2].project(point))
                reference = (near[1], (spot.x, spot.y))
        labels.append(f"{base}, near {reference[0]}" if reference
                      else f"{base}, no named place within {ROAD_M} m")
        references.append(reference)
    shared = Counter(labels)
    for n, ((_, xy, _), reference) in enumerate(zip(gates, references)):
        if shared[labels[n]] > 1 and reference:  # two gates, one name: say where each is from that place
            east, north = xy[0] - reference[1][0], xy[1] - reference[1][1]
            side = COMPASS[int((math.degrees(math.atan2(east, north)) + 22.5) // 45) % 8]
            labels[n] += f" ({max(round(math.hypot(east, north) / 10) * 10, 10)} m {side} of it)"
    return labels


def banned_sequences(relations, shapes, ends, nodes, ways, into, out):
    """OpenStreetMap turn restrictions as tuples of edges that may not be driven in that order (a single edge
    when the banned turn lies inside it).
    shapes: per edge, its points as (lon, lat) keys in driving order. ends: per edge (u, v)."""
    banned, counts = set(), Counter()
    present = {point for shape in shapes for point in shape}
    at = lambda n: key(nodes[n]["lon"], nodes[n]["lat"])

    def beside(way, node):
        ids = ways[way]["nodes"]
        return {at(ids[j]) for i, n in enumerate(ids) if n == node for j in (i - 1, i + 1) if 0 <= j < len(ids)}

    def via_path(start, way):
        """Edges running along a via way from node `start` to its other end."""
        on = {at(n) for n in ways[way]["nodes"]}
        other = ways[way]["nodes"][-1] if ways[way]["nodes"][0] == start else ways[way]["nodes"][0]
        queue, seen = [(start, [])], {start}
        while queue:
            node, path = queue.pop(0)
            if node == other:
                return path, other
            for i in out.get(node, ()):
                if ends[i][1] not in seen and set(shapes[i]) <= on:
                    seen.add(ends[i][1])
                    queue.append((ends[i][1], [*path, i]))
        return None, None

    for relation in relations:
        tags = relation["tags"]
        rule = tags.get("restriction") or tags.get("restriction:motorcar") or tags.get("restriction:motor_vehicle") \
            or tags.get("restriction:conditional", "").split("@")[0].strip()
        if not rule or not (rule.startswith("no_") or rule.startswith("only_")):
            counts["ignored: applies to other vehicles only"] += 1
            continue
        members = {r: [(m["type"], m["ref"]) for m in relation["members"] if m["role"] == r]
                   for r in ("from", "via", "to")}
        refs = [ref for r in ("from", "to") for kind, ref in members[r] if kind == "way"]
        if not all(members.values()):
            counts["incomplete in OpenStreetMap"] += 1
            continue
        if any(ref not in ways for ref in refs) or \
                any(ref not in (nodes if kind == "node" else ways) for kind, ref in members["via"]):
            counts["not needed: uses a road that is not in this map" if rule.startswith("no_")
                   else "could not be placed on the map"] += 1
            continue
        found = set()
        for _, from_way in members["from"]:
            for _, to_way in members["to"]:
                if members["via"][0][0] == "node":
                    first_node = last_node = members["via"][0][1]
                    middle = []
                else:  # walk the via ways from the one touching the from-way
                    pending = [ref for _, ref in members["via"]]
                    shared = set(ways[from_way]["nodes"]) & {n for w in pending for n in
                                                             (ways[w]["nodes"][0], ways[w]["nodes"][-1])}
                    if not shared:
                        continue
                    first_node = last_node = shared.pop()
                    middle = []
                    while pending:
                        way = next((w for w in pending
                                    if last_node in (ways[w]["nodes"][0], ways[w]["nodes"][-1])), None)
                        if way is None:
                            break
                        pending.remove(way)
                        path, last_node = via_path(last_node, way)
                        if path is None:
                            break
                        middle += path
                    if pending or last_node is None:
                        continue
                starts = [i for i in into.get(first_node, ()) if shapes[i][-2] in beside(from_way, first_node)]
                targets = {i for i in out.get(last_node, ()) if shapes[i][1] in beside(to_way, last_node)}
                if not starts or not targets:
                    continue
                for a in starts:
                    chain = (a, *middle)
                    if rule.startswith("only_"):  # every way off the allowed course is banned
                        course = [*middle]
                        for n, node in enumerate([ends[a][1], *[ends[i][1] for i in middle]]):
                            allowed = {course[n]} if n < len(course) else targets
                            found |= {(*chain[:n + 1], c) for c in out.get(node, ()) if c not in allowed}
                    else:
                        for b in targets:
                            back = ends[b] == ends[chain[-1]][::-1]
                            if rule == "no_u_turn" and from_way == to_way and not middle and not back:
                                continue
                            found.add((*chain, b))
        found |= inside_one_edge(rule, members, shapes, nodes, ways)
        if found:
            counts["applied"] += 1
        else:  # if a point the movement needs is on no segment at all, nobody can be routed through it
            vias = [n for kind, ref in members["via"] for n in ([ref] if kind == "node" else ways[ref]["nodes"])]
            missing = any(at(n) not in present for n in vias) or \
                any(all(not beside(ref, n) & present for n in vias if n in ways[ref]["nodes"])
                    for r in ("from", "to") for _, ref in members[r])
            counts["not needed: uses a road that is not in this map" if missing
                   else "could not be placed on the map"] += 1
        banned |= found
    return banned, counts


def inside_one_edge(rule, members, shapes, nodes, ways):
    """Simplifying the map can fold a whole turn into one segment; such a segment may not be driven."""
    at = lambda n: key(nodes[n]["lon"], nodes[n]["lat"])

    def runs(way):
        points = [at(n) for n in ways[way]["nodes"]]
        return [points, points[::-1]]

    found = set()
    for _, from_way in members["from"]:
        for _, to_way in members["to"]:
            for before in runs(from_way):
                if members["via"][0][0] == "node":
                    middle = [at(members["via"][0][1])]
                else:
                    middle = []
                    for _, way in members["via"]:
                        step = next((r for r in runs(way) if (middle[-1] if middle else before[-1]) == r[0]), None)
                        if step is None:
                            break
                        middle += step if not middle else step[1:]
                if not middle or middle[0] not in before:
                    continue
                n = before.index(middle[0])
                if n == 0:
                    continue
                for after in runs(to_way):
                    if middle[-1] not in after or after.index(middle[-1]) + 1 >= len(after):
                        continue
                    sequence = [before[n - 1], *middle, after[after.index(middle[-1]) + 1]]
                    if rule.startswith("no_"):
                        found |= {(i,) for i, s in enumerate(shapes)
                                  if any(s[k:k + len(sequence)] == sequence for k in range(len(s) - len(sequence) + 1))}
    return found


def segments_near(network, xy, direction, road_id=None):
    """Directed segments a report is about, and how far along each it is. If it cannot tell (two levels,
    unknown direction), all of them: a closure must never be driven through."""
    point = Point(xy)
    if road_id:
        named = [i for i, e in enumerate(network.edges) if f"{e.u}-{e.v}" == road_id]
        if named:
            return named, [network.edges[i].line.project(point) for i in named]
    found, offsets = [], []
    for i in network.tree.query(point, predicate="dwithin", distance=CFG["status"]["report_radius_m"]):
        edge = network.edges[i]
        offset = edge.line.project(point)
        if str(direction) == "unknown" or turn(edge.bearing(offset), BEARING[direction]) \
                <= CFG["status"]["report_bearing_deg"]:
            found.append(int(i))
            offsets.append(float(offset))
    return found, offsets


ROUNDABOUT_NAME = re.compile(r"\s*(rotary|roundabout)\b", re.IGNORECASE)  # "Rotary 14" means nothing to a driver


def incident_state(incident):
    claims = {claim for _, claim in incident.claims}
    if incident.road_closed:
        return CLOSED
    if incident.status in ("reopened", "withdrawn", "expired"):
        return CLEAR
    if incident.status == "verified" and claims == {"partial"}:
        return PARTIAL
    if claims == {"open"}:
        return CLEAR
    return WARNING


class PilotMap:
    place = PILOT  # where it is; another city gives its own (city_map.py)

    def __init__(self):
        nodes, ways = raw_map()
        self._read(system4.MAP, nodes, ways, json.loads((DATA / "restrictions.json").read_text(encoding="utf-8"))["elements"])

    def _read(self, graph_file, nodes, ways, relations):
        import osmnx as ox

        self.project = projector()
        self.network = from_graphml(graph_file, self.project)
        graph = ox.load_graphml(graph_file)
        shapes, self.lonlat, way_ids, ends = [], [], [], []
        ring = []  # edges tagged or named as a roundabout
        for u, v, data in graph.edges(data=True):  # same order as the network
            points = list(data["geometry"].coords) if data.get("geometry") is not None else \
                [(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in (u, v)]
            self.lonlat.append(points)
            shapes.append([key(*p) for p in points])
            ids = data["osmid"]
            way_ids.append(ids if isinstance(ids, list) else [ids])
            ends.append((u, v))
            if data.get("junction") == "roundabout" or ROUNDABOUT_NAME.match(str(data.get("name") or "")):
                ring.append(len(ends) - 1)
        self.roundabouts = set(ring)

        stop = {key(n["lon"], n["lat"]) for n in nodes.values() if n.get("tags", {}).get("barrier") in CFG["barriers"]
                and n.get("tags", {}).get("access") not in ("yes", "permissive")}
        gate_nodes = {key(n["lon"], n["lat"]): n for n in nodes.values()
                      if n.get("tags", {}).get("barrier") in ("gate", "lift_gate")}
        self.gates = set(gate_nodes)
        through = {}
        for i, s in enumerate(shapes):
            for point in set(s) & self.gates:
                through.setdefault(point, []).append(i)
        self.gate_list = [Gate(str(gate_nodes[p]["id"]), self.xy(p[1], p[0]), tuple(edges),
                               restricted(gate_nodes[p].get("tags", {})), gate_nodes[p].get("tags", {}).get("locked") == "yes",
                               one_name(next((self.network.edges[i].name for i in edges if self.network.edges[i].name), "")))
                          for p, edges in sorted(through.items())]
        labels = gate_labels([(g.road, g.xy, gate_nodes[p].get("tags", {}).get("name", ""))
                              for g, p in zip(self.gate_list, sorted(through))], self.landmarks(),
                             [(one_name(e.name), e.line) for e in self.network.edges if e.name])
        self.gate_list = [replace(g, label=label) for g, label in zip(self.gate_list, labels)]
        closed_ways = {w for w, d in ways.items() if any(d.get("tags", {}).get(t) in CFG["no_access"]
                                                         for t in ("access", "vehicle", "motor_vehicle"))}
        barrier = {i for i, s in enumerate(shapes) if stop & set(s)}
        private = {i for i, ids in enumerate(way_ids) if closed_ways & set(ids)}
        self.shapes = shapes
        self.notes = {}

        self.banned, self.restriction_counts = banned_sequences(relations, shapes, ends, nodes, ways,
                                                                self.network.into, self.network.out)
        turns = {b[0] for b in self.banned if len(b) == 1}
        self.banned = {b for b in self.banned if len(b) > 1}
        self.unusable = barrier | private | turns
        self.unusable_counts = {"barrier": len(barrier), "no access": len(private), "banned turn inside": len(turns)}
        self.links = build_links(self.network)
        self.link_of = {i: n for n, link in enumerate(self.links) for i in link}
        # One spelling of each name, for showing. Only after the links: they are cut by name, and the recorded bus
        # speeds are filed by link number.
        for edge in self.network.edges:
            edge.name = one_name(edge.name)
        self.centre = self.xy(self.place["centre"]["lat"], self.place["centre"]["lon"])
        self.summary, self.usual = self._tables()

    def landmarks(self):
        """(name, xy) of mapped places a person would know. Hospitals alone if `fetch` has not been run since."""
        out = []
        for file in ("landmarks.json", "hospitals.json"):
            if not (DATA / file).exists():
                continue
            for e in json.loads((DATA / file).read_text(encoding="utf-8"))["elements"]:
                tags = e.get("tags", {})
                name = tags.get("name:en") or tags.get("name")
                where = e if "lat" in e else e.get("center")
                if name and where:
                    out.append((name, self.xy(where["lat"], where["lon"])))
        return out

    def xy(self, lat, lon):
        x, y = self.project(lon, lat)
        return float(x), float(y)

    def _tables(self):
        mark = system4.fingerprint()
        records = [json.loads(p.read_text()) for p in (system4.WORK / "hours").glob("*.json")]
        if not records and not (system4.WORK / "usual_speeds.parquet").exists():  # nothing recorded yet
            print("No bus recording yet: every road speed is an assumption (backend/config/route.yaml).")
            return self._no_tables()
        if not records or any(r["fingerprint"] != mark for r in records):
            raise SystemExit("System 4 results are missing or from older code: run  python backend/src/system4.py update")
        return (pd.read_parquet(system4.WORK / "summary_15min.parquet"),
                pd.read_parquet(system4.WORK / "usual_speeds.parquet"))

    @staticmethod
    def _no_tables():
        return (pd.DataFrame(columns=["link", "bin_start_utc", "low_data"]).astype({"low_data": bool, "bin_start_utc": "datetime64[ns, UTC]"}),
                pd.DataFrame(columns=["link", "time_ist", "days", "low_data"]).astype({"low_data": bool}))

    def has_bus_data(self):
        return len(self.summary) > 0

    def latest_time(self):
        """Where the bus data ends; the present if there is none."""
        if not self.has_bus_data():
            return pd.Timestamp.now(tz="UTC")
        return self.summary.bin_start_utc.max() + pd.Timedelta(minutes=15)

    def speeds(self, now, live=False):
        """One Speed per edge, by the order: recent bus, usual bus, road-type median, assumption."""
        rules = CFG["speed"]

        def measured(row, source):
            ratio = row.bus_speed_without_stop_kmh / row.bus_speed_kmh  # leave out likely time at bus stops
            kmh = row.bus_speed_without_stop_kmh
            return Speed(kmh, min(row.p25_kmh * ratio, kmh), max(row.p75_kmh * ratio, kmh), source)

        good = self.summary[~self.summary.low_data]
        end = good.bin_start_utc + pd.Timedelta(minutes=15)
        recent = good[(end <= now) & (end > now - pd.Timedelta(minutes=rules["recent_min"]))]
        recent = {r.link: measured(r, "a recent bus")
                  for r in recent.sort_values("bin_start_utc").itertuples()}
        if live:  # the running app takes "recent" from the last 30 minutes only (backend/src/live_bus.py)
            recent = {}
        local = now + IST
        of_day = f"{local.hour:02d}:{local.minute // 15 * 15:02d}"
        usual = self.usual[(~self.usual.low_data) & (self.usual.days >= rules["usual_min_days"])
                           & (self.usual.time_ist == of_day)]
        usual = {r.link: measured(r, "b usual bus") for r in usual.itertuples()}

        kinds = good[end <= now].copy()
        kinds["kind"] = [self.network.edges[self.links[n][0]].highway for n in kinds.link]
        types = {}
        for kind, group in kinds.groupby("kind"):
            v = group.bus_speed_without_stop_kmh
            if len(v) >= rules["type_min_cells"]:
                types[kind] = Speed(v.median(), v.quantile(.25), v.quantile(.75), "c road-type median")

        out = []
        for i, edge in enumerate(self.network.edges):
            speed = recent.get(self.link_of[i]) or usual.get(self.link_of[i]) or types.get(edge.highway)
            if speed is None:
                kmh = rules["assumed_kmh"].get(edge.highway.removesuffix("_link"), rules["assumed_kmh"]["other"])
                spread = rules["assumed_range"]
                speed = Speed(kmh, kmh * (1 - spread), kmh * (1 + spread), "d assumption")
            out.append(speed)
        return out

    def engine(self, now=None):
        now = self.latest_time() if now is None else now
        router = Router(self.network, self.speeds(now), self.banned, self.unusable, self.notes)
        engine = Engine(router, centre=self.centre, radius_m=self.place["radius_m"])
        engine.set_gates(self.gate_list)
        engine.roundabouts = self.roundabouts
        return engine

    def hospitals(self, engine):
        out = []
        for e in json.loads((DATA / "hospitals.json").read_text(encoding="utf-8"))["elements"]:
            name = e.get("tags", {}).get("name")
            lat, lon = (e["lat"], e["lon"]) if "lat" in e else (e["center"]["lat"], e["center"]["lon"])
            if name and engine.snap(self.xy(lat, lon)) is not None:
                out.append({"name": name, "lat": lat, "lon": lon})
        return sorted(out, key=lambda h: h["name"])

    # ---- road status from Systems 5 and 2 ----------------------------------

    def segments(self, lat, lon, direction, road_id=None):
        return segments_near(self.network, self.xy(lat, lon), direction, road_id)

    def from_incident(self, desk, incident, now):
        """A System 5 incident as a road status message. Only an operator or authority closure blocks."""
        first = next(r for r in incident.reports if r.report_id == incident.incident_id)
        ids = {r.report_id for r in incident.reports}
        newest = max([r.received_at for r in incident.reports]
                     + [a.at for a in desk.actions if a.report_id in ids and a.at <= now])
        edges, offsets = self.segments(first.lat, first.lon, first.direction, first.road_id)
        return Update(incident.incident_id, newest.timestamp(), incident_state(incident), tuple(edges),
                      f"{first.type} ({incident.status})", tuple(offsets))

    def from_camera(self, camera_id, status, edges, at):
        """A System 2 status for the segments a camera watches. A camera never closes a road."""
        state = {"open": CLEAR, "partial": PARTIAL, "suspected_closed": WARNING, "uncertain": WARNING}[status]
        return Update(f"camera-{camera_id}", at.timestamp(), state, tuple(edges), f"camera says {status}")


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        fetch()
        fetch(landmarks=True)
    else:
        pilot = PilotMap()
        places = pilot.hospitals(pilot.engine())
        print(f"{len(places)} named hospitals that can be routed to. {HOSPITAL_NOTE}")
        for h in places:
            print(f"  {h['name']}  ({h['lat']:.5f}, {h['lon']:.5f})")
