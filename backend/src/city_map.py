"""Gurugram for the route engine: the same reading of the map as in route_map.py, on the roads that v1/roads.py fetched.

    python backend/src/city_map.py      # makes backend/data/gurugram/engine.pkl (about a minute); api_run.py does it by itself when needed

There is no bus data for Gurugram. Every speed is an ASSUMPTION by kind of road (backend/config/route.yaml, assumed_kmh), and says so.
Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import hashlib
import json
import math
import pickle
import re
from dataclasses import replace
from pathlib import Path

import yaml

from api_service import Environment
from eta_network import ROOT, projector
from route_map import PilotMap
from v1.roads import CFG, DATA

READABLE = re.compile(r"[A-Za-z0-9\u0900-\u097F]")  # a few places in OpenStreetMap have a name in another script only
CACHE = DATA / "engine.pkl"
NEAR = DATA / "engine_roads.graphml"
PLACE = {"centre": CFG["centre"], "radius_m": CFG["engine"]["radius_m"], "city": CFG["city"]}
DEMO = yaml.safe_load((ROOT / "config" / "gurugram_transfer.yaml").read_text(encoding="utf-8"))
ATTRIBUTION = "Road map (c) OpenStreetMap contributors, ODbL. Speeds are assumptions by kind of road, not measured."


def read_osm(path):
    """(nodes, ways, turn restrictions) of an OpenStreetMap XML file, in the shape of the JSON downloads."""
    import xml.etree.ElementTree as etree

    nodes, ways, relations = {}, {}, []
    for _, item in etree.iterparse(path):
        if item.tag not in ("node", "way", "relation"):
            continue
        tags, ref = {t.get("k"): t.get("v") for t in item.findall("tag")}, int(item.get("id"))
        if item.tag == "node":
            nodes[ref] = {"id": ref, "lat": float(item.get("lat")), "lon": float(item.get("lon")), "tags": tags}
        elif item.tag == "way":
            ways[ref] = {"id": ref, "nodes": [int(n.get("ref")) for n in item.findall("nd")], "tags": tags}
        else:
            relations.append({"tags": tags, "members": [{"type": m.get("type"), "ref": int(m.get("ref")), "role": m.get("role")} for m in item.findall("member")]})
        item.clear()
    return nodes, ways, relations


def boundary():
    from shapely.geometry import shape

    found = json.loads((DATA / "boundary.geojson").read_text(encoding="utf-8"))["features"]
    return shape(next(f["geometry"] for f in found if f["properties"]["relation"] == CFG["engine"]["boundary_relation"]))


def trim():
    """The road graph inside the city and near its centre."""
    import osmnx as ox
    from shapely import contains_xy

    graph = ox.load_graphml(DATA / "roads.graphml")
    names = list(graph.nodes)
    x, y = ([graph.nodes[n][k] for n in names] for k in "xy")
    centre, wide = CFG["centre"], 111_320 * math.cos(math.radians(CFG["centre"]["lat"]))
    inside = contains_xy(boundary().buffer(0.0005), x, y)
    out = [n for n, a, b, ok in zip(names, x, y, inside)
           if not ok or math.hypot((a - centre["lon"]) * wide, (b - centre["lat"]) * 111_320) > PLACE["radius_m"]]
    graph.remove_nodes_from(out)
    ox.save_graphml(graph, NEAR)


class GurugramMap(PilotMap):
    place = PLACE

    def __init__(self):
        trim()
        self._read(NEAR, *read_osm(DATA / "roads.osm"))

    def landmarks(self):
        out = []
        for e in json.loads((DATA / "places.json").read_text(encoding="utf-8"))["elements"]:
            name, where = e.get("tags", {}).get("name:en") or e.get("tags", {}).get("name"), e if "lat" in e else e.get("center")
            if name and where and READABLE.search(name):
                out.append((name, self.xy(where["lat"], where["lon"])))
        return out

    def _tables(self):
        return self._no_tables()

    def __getstate__(self):
        return {k: v for k, v in self.__dict__.items() if k != "project"}

    def __setstate__(self, kept):
        self.__dict__.update(kept, project=projector())


def mark():
    """Changes with the roads, the settings and the code that reads them."""
    digest = hashlib.sha256()
    for name in ("roads.graphml", "roads.osm", "boundary.geojson"):
        found = (DATA / name).stat()
        digest.update(f"{name}{found.st_size}{found.st_mtime_ns}".encode())
    for path in (Path(__file__), ROOT / "src" / "route_map.py", ROOT / "config" / "gurugram.yaml", ROOT / "config" / "route.yaml"):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def load():
    """The map, from our own saved copy if that is still right."""
    wanted = mark()
    if CACHE.exists():
        try:
            with CACHE.open("rb") as handle:
                if pickle.load(handle) == wanted:
                    return pickle.load(handle)
        except Exception as error:  # a damaged copy is simply made again
            print(f"saved Gurugram map not used: {type(error).__name__}", flush=True)
    print("Reading the Gurugram roads for the route engine (about a minute, once)...", flush=True)
    made = GurugramMap()
    with CACHE.with_suffix(".tmp").open("wb") as handle:
        pickle.dump(wanted, handle)
        pickle.dump(made, handle, protocol=5)
    CACHE.with_suffix(".tmp").replace(CACHE)
    return made


class GurugramEnvironment(Environment):
    city, attribution = CFG["city"], ATTRIBUTION

    def __init__(self, now=None):
        self.pilot = load()
        self.engine = self.pilot.engine()
        rule = CFG["engine"]
        self.engine.router.turn_s = rule["turn_s"], rule["uturn_s"]
        slow = lambda e: not e.name and e.highway in ("residential", "service", "living_street", "unclassified")
        self.engine.router.speeds = [replace(s, kmh=k, low_kmh=k * s.low_kmh / s.kmh, high_kmh=k * s.high_kmh / s.kmh) if slow(e) and s.kmh > (k := rule["lane_kmh"]) else s
                                     for e, s in zip(self.engine.router.net.edges, self.engine.router.speeds)]
        for h in DEMO["hospitals"]:
            if h["id"] in rule["address_road"]:
                self.engine.front(self.xy(h["lat"], h["lon"]), rule["address_road"][h["id"]])
        self.info = {"centre": CFG["centre"], "radius_m": PLACE["radius_m"], "attribution": ATTRIBUTION, "bus_data_until": "none, all speeds are assumptions",
                     "starts": [{"id": h["id"], "lat": h["lat"], "lon": h["lon"], "en": h["name"], "hi": h["name"]} for h in DEMO["hospitals"]]}

    def xy(self, lat, lon):
        return self.pilot.xy(lat, lon)

    def latlon(self, x, y):
        lon, lat = self.pilot.project(x, y, direction="INVERSE")
        return float(lat), float(lon)

    def landmark(self):
        at = CFG["engine"]["landmark"]
        return at["name"], self.xy(at["lat"], at["lon"])

    def hospitals(self):
        return [{"name": h["name"], "lat": h["lat"], "lon": h["lon"], "main": n} for n, h in enumerate(DEMO["hospitals"])]

    def places(self):
        if not hasattr(self, "_places"):
            self._places = self.pilot.landmarks()
        return self._places

    def bus_data_until(self):
        return None

    def watch_buses(self):
        """No bus reports its place in Gurugram (other/docs/DATASET_AUDIT.md)."""

    def roads(self):
        found = json.loads((DATA / "map_roads.geojson").read_text(encoding="utf-8"))
        for f in found["features"]:
            f["properties"]["raised"] = False
        return found


if __name__ == "__main__":
    import city_map  # so that the saved copy names the class where the server finds it

    made = city_map.load()
    print(f"{len(made.network.edges):,} directed road segments, {len(made.unusable):,} of them not used {made.unusable_counts}, "
          f"{len(made.gate_list)} mapped gates, turn restrictions: {dict(made.restriction_counts)}")
