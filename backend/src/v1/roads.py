"""Gurugram's roads from OpenStreetMap: one bounded download, used by our own route preview and by OSRM.

    python backend/src/v1/roads.py fetch     # -> backend/data/gurugram/roads.osm (only if missing), places.json
    python backend/src/v1/roads.py names     # -> map_roads.geojson and map_places.geojson again, for the screens
    python backend/src/v1/roads.py build     # -> roads.graphml, and backend/results/v1/roads_report.md

Map data (c) OpenStreetMap contributors, ODbL 1.0. What OpenStreetMap does not have is counted as missing, never filled in.
"""
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = ROOT / "data" / "gurugram", ROOT / "results" / "v1"
CFG = yaml.safe_load((ROOT / "config" / "gurugram.yaml").read_text(encoding="utf-8"))
SERVERS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
WAY_TAGS = ["name", "highway", "oneway", "junction", "bridge", "tunnel", "layer", "service", "access", "motor_vehicle", "maxspeed", "lanes", "ref"]


def box():
    b = CFG["bbox"]
    return f"{b['south']},{b['west']},{b['north']},{b['east']}"


def ask(query, tries=4):
    """The public OpenStreetMap query service is often busy: wait and try the other one."""
    import requests

    for attempt in range(tries):
        try:
            reply = requests.post(SERVERS[attempt % 2], data={"data": query}, headers={"User-Agent": "routing-research-client"}, timeout=300)
            if reply.ok and b"runtime error" not in reply.content[-2000:]:
                return reply.content
            print("busy", reply.status_code, flush=True)
        except requests.RequestException as error:
            print("no answer:", type(error).__name__, flush=True)
        time.sleep(10 * (attempt + 1))
    raise SystemExit("OpenStreetMap's query service is busy. Run this again later.")


def fetch():
    DATA.mkdir(parents=True, exist_ok=True)
    kinds = "|".join(CFG["highways"])
    if not (DATA / "roads.osm").exists():
        whole = ask(f'[out:xml][timeout:280];(way["highway"~"^({kinds})(_link)?$"]({box()});relation["type"="restriction"]({box()}););(._;>;);out meta;')
        (DATA / "roads.osm").write_bytes(whole)
    if not (DATA / "places.json").exists():
        area = 3600000000 + CFG["boundary_relation"]
        found = ask(f'[out:json][timeout:180];area({area})->.g;(nwr["amenity"="hospital"](area.g)({box()});nwr["healthcare"="hospital"](area.g)({box()});'
                    f'nwr["emergency"~"entrance|emergency_ward"](area.g)({box()}););out center tags;')
        (DATA / "places.json").write_bytes(found)
    print("roads.osm", (DATA / "roads.osm").stat().st_size // 1_000_000, "MB; places", len(json.loads((DATA / "places.json").read_bytes())["elements"]))


def read_ways():
    """[(OpenStreetMap way number, its tags, [(lon, lat)])] of the downloaded file."""
    import xml.etree.ElementTree as etree

    points, ways = {}, []
    for _, item in etree.iterparse(DATA / "roads.osm"):
        if item.tag == "node":
            points[item.get("id")] = float(item.get("lon")), float(item.get("lat"))
        elif item.tag == "way":
            line = [points[n.get("ref")] for n in item.findall("nd") if n.get("ref") in points]
            if len(line) > 1:
                ways.append((int(item.get("id")), {t.get("k"): t.get("v") for t in item.findall("tag")}, line))
        if item.tag in ("node", "way", "relation"):
            item.clear()
    return ways


def draw(graph):
    """The roads a screen draws: main roads everywhere, every road near the hospitals. One line per road, both directions."""
    import csv

    from shapely.geometry import LineString, mapping

    with (ROOT / "data" / "hospitals" / "Raahi_Gurugram.csv").open(encoding="utf-8-sig", newline="") as handle:
        homes = [(float(r["campus_lat"]), float(r["campus_lon"])) for r in csv.DictReader(handle)]
    main = {"motorway", "trunk", "primary", "secondary", "tertiary"}
    first = lambda v: v[0] if isinstance(v, list) else v
    seen, features = set(), []
    for u, v, d in graph.edges(data=True):
        kind = first(d["highway"]).removesuffix("_link")
        a = graph.nodes[u]
        if (min(u, v), max(u, v), round(d["length"])) in seen or kind not in main and all(math.hypot(a["y"] - y, (a["x"] - x) * 0.88) > 0.011 for y, x in homes):
            continue
        seen.add((min(u, v), max(u, v), round(d["length"])))
        line = d.get("geometry") or LineString([(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in (u, v)])
        features.append({"type": "Feature", "properties": {"kind": kind, "name": first(d.get("name", "")) or "", **({"ref": first(d["ref"])} if d.get("ref") else {}),
                                                          **({"link": 1} if first(d["highway"]).endswith("_link") else {})},
                         "geometry": mapping(line.simplify(0.00001) if kind in main else line)})
    text = json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":"))
    (DATA / "map_roads.geojson").write_text(re.sub(r"(\d\.\d{6})\d+", r"\1", text), encoding="utf-8")


def places():
    """Names of places for the screen: junctions, stations and stops that OpenStreetMap names, inside Gurugram district. Only what is in the downloaded
    file, at the place where it is mapped; a district or sector without a mapped point has no name here."""
    import xml.etree.ElementTree as etree

    from shapely.geometry import Point, shape

    outline = json.loads((DATA / "boundary.geojson").read_text(encoding="utf-8"))
    outline = shape(outline["features"][0]["geometry"] if "features" in outline else outline.get("geometry") or outline)
    found = {}
    for _, item in etree.iterparse(DATA / "roads.osm"):
        if item.tag == "node":
            tags = {t.get("k"): t.get("v") for t in item.findall("tag")}
            name = (tags.get("name:en") or tags.get("name", "")).strip()
            kind = place_kind(name, tags)
            at = float(item.get("lon")), float(item.get("lat"))
            if kind and outline.contains(Point(at)):
                near = found.setdefault(name, [])
                if all(math.hypot(at[1] - y, (at[0] - x) * 0.88) > 0.01 for _, (x, y) in near):  # both sides of a road, once
                    near.append((kind, at))
        if item.tag in ("node", "way", "relation"):
            item.clear()
    rows = [{"type": "Feature", "properties": {"name": name, "kind": kind}, "geometry": {"type": "Point", "coordinates": at}} for name, all_ in sorted(found.items()) for kind, at in all_]
    (DATA / "map_places.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": rows}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return rows


def place_kind(name, tags):
    """village, junction, station or stop; None for gates, shops, numbered ramps and the like."""
    if len(name) < 3 or re.match(r"(entry|exit)\b", name, re.I):
        return None
    if tags.get("place") in ("city", "town", "village", "suburb", "neighbourhood", "quarter", "hamlet", "locality"):
        return "village"
    if re.search(r"\b(metro|railway) station$", name, re.I):
        return "station"
    if tags.get("junction") == "yes" or tags.get("highway") == "motorway_junction" or name.endswith("Chowk") and "public_transport" not in tags:
        return "junction"
    return "stop" if tags.get("public_transport") in ("platform", "station") else None


def names():
    """Only the files a screen draws, from the road map that is here already."""
    import osmnx as ox

    draw(ox.load_graphml(DATA / "roads.graphml"))
    print(len(places()), "names of places")


def build():
    import xml.etree.ElementTree as etree

    import osmnx as ox

    ox.settings.useful_tags_way = WAY_TAGS
    graph = ox.graph_from_xml(DATA / "roads.osm", bidirectional=False, simplify=False, retain_all=True)
    raw_nodes = graph.number_of_nodes()
    graph = ox.simplify_graph(graph, edge_attrs_differ=["bridge", "tunnel", "layer", "access", "motor_vehicle"])
    ox.save_graphml(graph, DATA / "roads.graphml")

    draw(graph)
    places()

    ways, restrictions = Counter(), Counter()
    kinds = Counter()
    for _, item in etree.iterparse(DATA / "roads.osm"):
        if item.tag not in ("way", "relation"):
            continue
        tags = {t.get("k"): t.get("v") for t in item.findall("tag")}
        if item.tag == "relation":
            restrictions[tags.get("restriction", "other (conditional or by vehicle)")] += 1
        else:
            kinds[tags["highway"]] += 1
            ways["all"] += 1
            for key in ("oneway", "bridge", "tunnel", "maxspeed", "lanes", "name"):
                ways[key] += key in tags
            ways["service"] += tags["highway"] == "service"
        item.clear()
    import networkx as nx

    strong = max(nx.strongly_connected_components(graph), key=len)
    crossings = sum(len(set(graph.predecessors(n)) | set(graph.successors(n))) >= 3 for n in graph)
    places = json.loads((DATA / "places.json").read_bytes())["elements"]
    hospitals = [p for p in places if p["tags"].get("amenity") == "hospital" or p["tags"].get("healthcare") == "hospital"]
    entrances = [p for p in places if "emergency" in p["tags"] and p not in hospitals]
    km = sum(d["length"] for *_, d in graph.edges(data=True)) / 1000
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Gurugram road map", "", "Map data (c) OpenStreetMap contributors, ODbL 1.0. Area: " + box() + " (south, west, north, east).",
             "The box touches Delhi and Faridabad; the hospitals are only those inside Gurugram district.", "",
             "| what | how many |", "|---|---|",
             f"| road pieces as mapped (ways) | {ways['all']:,} |", f"| directed road segments / junctions and ends | {graph.number_of_edges():,} / {graph.number_of_nodes():,} (from {raw_nodes:,} points) |",
             f"| length, counting both directions | {km:,.0f} km |", f"| crossings with 3 or more arms | {crossings:,} |",
             f"| junctions in the largest part where every place can reach every other | {len(strong) / graph.number_of_nodes():.1%} |",
             f"| ways with a one-way tag | {ways['oneway']:,} |", f"| bridge or flyover ways / tunnel or underpass ways | {ways['bridge']:,} / {ways['tunnel']:,} |",
             f"| ways tagged highway=service (service roads, driveways) | {ways['service']:,} |", f"| turn restrictions | {sum(restrictions.values()):,} |",
             f"| hospitals in Gurugram district / mapped emergency entrances | {len(hospitals)} / {len(entrances)} |", "",
             "Missing in OpenStreetMap (not filled in):", "", f"- a speed limit on {1 - ways['maxspeed'] / ways['all']:.0%} of the ways, lanes on {1 - ways['lanes'] / ways['all']:.0%}, a name on {1 - ways['name'] / ways['all']:.0%}",
             "- few turn restrictions are mapped, so a route can contain a turn that is not allowed", "",
             "Road kinds: " + ", ".join(f"{k} {n:,}" for k, n in kinds.most_common()) + ".",
             "", "Turn restrictions: " + (", ".join(f"{k} {n}" for k, n in restrictions.most_common()) or "none") + "."]
    (OUT / "roads_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "names": names}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
