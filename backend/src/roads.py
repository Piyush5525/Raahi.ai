"""Pilot road map: the drivable OpenStreetMap network within 5 km of AIIMS. Map data (c) OpenStreetMap contributors.

    python backend/src/roads.py     # -> backend/data/eta/aiims_roads.graphml, backend/results/eta/roads_preview.png and roads_report.md

Roads stay directed. A flyover and the road below it share no node in OpenStreetMap, and bridge, tunnel and
layer changes stay as segment boundaries, so they are never joined here.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import osmnx as ox
import yaml
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT, CACHE = ROOT / "data" / "eta", ROOT / "results" / "eta", ROOT / "data" / "osm_cache"
PILOT = yaml.safe_load((ROOT / "config" / "pilot.yaml").read_text(encoding="utf-8"))
LEVEL_TAGS = ["bridge", "tunnel", "layer"]


def area(lat, lon, radius_m):
    """A circle of radius_m as a latitude / longitude polygon."""
    projected, crs = ox.projection.project_geometry(Point(lon, lat))
    return ox.projection.project_geometry(projected.buffer(radius_m), crs=crs, to_latlong=True)[0]


def download():
    ox.settings.cache_folder = str(CACHE)
    ox.settings.useful_tags_way = sorted({*ox.settings.useful_tags_way, "layer"})
    centre = PILOT["centre"]
    return ox.graph_from_polygon(area(centre["lat"], centre["lon"], PILOT["radius_m"]),
                                 network_type="drive", simplify=False)


def raw_way_tags():
    """Tags as mapped. The graph itself fills in `oneway` even where nobody tagged it."""
    tags = {}
    for path in CACHE.glob("*.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        for element in content.get("elements", []) if isinstance(content, dict) else []:
            if element["type"] == "way":
                tags[element["id"]] = element.get("tags", {})
    return tags


def missing(graph, tags):
    """{tag: (share of ways without it, share of road length without it)} for the ways in the unsimplified graph."""
    length = {}
    for _, _, data in graph.edges(data=True):
        length[data["osmid"]] = length.get(data["osmid"], 0.0) + data["length"]
    out = {}
    for key in ("maxspeed", "lanes", "oneway"):
        without = [way for way in length if key not in tags[way]]
        out[key] = (len(without) / len(length), sum(length[w] for w in without) / sum(length.values()))
    return len(length), out


def line(graph, u, v, data):
    return data.get("geometry") or LineString([(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in (u, v)])


def level_crossings(graph):
    """Places where a bridge or tunnel passes over or under another road without a junction."""
    edges = [((u, v), line(graph, u, v, d), any(d.get(t) for t in LEVEL_TAGS)) for u, v, d in graph.edges(data=True)]
    tree = STRtree([shape for _, shape, _ in edges])
    found = set()
    for ends, shape, raised in edges:
        if not raised:
            continue
        for j in tree.query(shape, predicate="crosses"):
            other_ends = edges[j][0]
            if not set(ends) & set(other_ends):
                found.add(frozenset((frozenset(ends), frozenset(other_ends))))
    return len(found)


def preview(graph, path):
    fig, ax = plt.subplots(figsize=(10, 10))
    styles = {"bridge": ("#d62728", 1.8), "tunnel": ("#1f77b4", 1.8), "road": ("#555555", 0.5)}
    for u, v, data in graph.edges(data=True):
        kind = "bridge" if data.get("bridge") else "tunnel" if data.get("tunnel") else "road"
        x, y = line(graph, u, v, data).xy
        ax.plot(x, y, color=styles[kind][0], linewidth=styles[kind][1], zorder=2 if kind == "road" else 3)
    centre = PILOT["centre"]
    ax.plot(*area(centre["lat"], centre["lon"], PILOT["radius_m"]).exterior.xy, color="#999999", linestyle="--")
    ax.plot(centre["lon"], centre["lat"], "*", color="#ff7f0e", markersize=18, zorder=4)
    for kind, (colour, width) in styles.items():
        ax.plot([], [], color=colour, linewidth=width, label=kind)
    ax.legend(loc="upper right")
    ax.set_aspect(1 / 0.878)  # cos(28.56 degrees): metres look alike in both directions
    ax.set_title("Drivable roads within 5 km of AIIMS, New Delhi\nMap data (c) OpenStreetMap contributors (ODbL)")
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    raw = download()
    graph = ox.simplify_graph(raw, edge_attrs_differ=LEVEL_TAGS)
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(graph, DATA / "aiims_roads.graphml")
    preview(graph, OUT / "roads_preview.png")

    ways, gaps = missing(raw, raw_way_tags())
    directed = graph.number_of_edges()
    one_way = sum(bool(d["oneway"]) for *_, d in graph.edges(data=True))
    streets = ox.convert.to_undirected(graph).number_of_edges()
    total_km = sum(d["length"] for *_, d in raw.edges(data=True)) / 1000
    count = lambda tag: sum(bool(d.get(tag)) for *_, d in graph.edges(data=True))
    lines = ["# Pilot road map: 5 km around AIIMS, New Delhi", "",
             "Map data (c) OpenStreetMap contributors, ODbL. Largest connected drivable network only.", "",
             f"- Junction and end points: {graph.number_of_nodes()}",
             f"- Directed road segments: {directed} ({one_way} of them one-way); as undirected streets: {streets}",
             f"- OpenStreetMap ways: {ways}; directed length: {total_km:.0f} km",
             f"- Directed segments tagged bridge: {count('bridge')}, tunnel: {count('tunnel')}",
             f"- Places where a bridge or tunnel segment crosses another with no junction: {level_crossings(graph)}",
             "", "## Missing data", "", "| tag | ways without it | share of road length without it |",
             "|---|---|---|"]
    lines += [f"| {key} | {by_way:.0%} | {by_length:.0%} |" for key, (by_way, by_length) in gaps.items()]
    lines += ["", "A way with no `oneway` tag is treated as two-way (the OpenStreetMap convention), except where the "
                  "road type implies one direction, such as roundabouts. A missing tag is not proof the road is two-way."]
    (OUT / "roads_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
