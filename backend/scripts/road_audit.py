"""How long the roads of our map are, by kind and by area, and why there is more than one true answer. Reads only; changes nothing.

    python backend/scripts/road_audit.py            # about half a minute
    python backend/scripts/road_audit.py --paths    # also asks OpenStreetMap once for footpaths, tracks and cycleways, which our map leaves out

Three different lengths: every road drawn once (physical); every road once for each direction that may be driven (what a route engine counts);
and physical inside an area. A road drawn as two carriageways is two lines in OpenStreetMap, so it counts twice in the first one too; the
one-way column shows how much that can be.
"""
import json
import math
import sys
import xml.etree.ElementTree as etree
from collections import Counter, defaultdict
from pathlib import Path

import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from v1.roads import CFG, DATA, ask, box

OUT = ROOT / "results" / "v1" / "road_audit.json"
NAMES = {"motorway": "Motorways", "trunk": "Trunk roads (national highways)", "primary": "Primary roads", "secondary": "Secondary roads", "tertiary": "Tertiary roads", "unclassified": "Small through roads (unclassified)",
         "residential": "Residential streets", "living_street": "Living streets", "service": "Service roads and driveways", "road": "Kind not known"}
CLOSED = {"no", "private", "customers", "delivery", "permit", "destination", "agricultural", "forestry", "military", "residents", "employees"}
WALK = "footway|path|steps|cycleway|track|pedestrian|bridleway|corridor"


def metres(a, b):
    """Between two (lon, lat), good to a few millimetres at the length of a road piece."""
    wide = 111_320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * wide, (a[1] - b[1]) * 110_770)


def read():
    points, ways = {}, []
    for _, item in etree.iterparse(DATA / "roads.osm"):
        if item.tag == "node":
            points[item.get("id")] = float(item.get("lon")), float(item.get("lat"))
        elif item.tag == "way":
            ways.append(({t.get("k"): t.get("v") for t in item.findall("tag")}, [n.get("ref") for n in item.findall("nd")]))
        if item.tag in ("node", "way", "relation"):
            item.clear()
    return points, ways


def directions(tags):
    one = tags.get("oneway", "no") in ("yes", "1", "true", "-1", "reverse") or tags.get("junction") in ("roundabout", "circular") or tags["highway"].startswith("motorway") and tags.get("oneway") != "no"
    return 1 if one else 2


def areas():
    found = {f["properties"]["relation"]: shapely.geometry.shape(f["geometry"]) for f in json.loads((DATA / "boundary.geojson").read_text(encoding="utf-8"))["features"]}
    b, centre, r = CFG["bbox"], CFG["centre"], CFG["engine"]["radius_m"]
    wide = r / (111_320 * math.cos(math.radians(centre["lat"])))
    ring = shapely.Polygon([(centre["lon"] + wide * math.cos(t * math.pi / 90), centre["lat"] + r / 110_770 * math.sin(t * math.pi / 90)) for t in range(180)])
    return {"box": shapely.box(b["west"], b["south"], b["east"], b["north"]), "district": found[CFG["boundary_relation"]], "city": found[CFG["engine"]["boundary_relation"]],
            "engine": shapely.intersection(found[CFG["engine"]["boundary_relation"]], ring)}


def measure(points, ways):
    """Each stretch between two neighbouring points is given to an area by its middle: a stretch is a few metres to some hundred metres long."""
    place, seen, total = areas(), {}, defaultdict(Counter)
    stretches, twice = [], Counter()
    for n, (tags, refs) in enumerate(ways):
        kind = tags["highway"].removesuffix("_link")
        for a, b in zip(refs, refs[1:]):
            if a == b or a not in points or b not in points:
                continue
            key = (a, b) if a < b else (b, a)
            long = metres(points[a], points[b])
            if key in seen:  # the same two points joined by a second way
                twice["same points"] += long
                continue
            seen[key] = n
            stretches.append((n, kind, long, (points[a][0] + points[b][0]) / 2, (points[a][1] + points[b][1]) / 2, points[a], points[b]))
    laid = Counter((min(s[5], s[6]), max(s[5], s[6])) for s in stretches)
    where = {name: shapely.contains_xy(shape, [s[3] for s in stretches], [s[4] for s in stretches]) for name, shape in place.items()}
    spots = {}
    for i, (n, kind, long, *_, p, q) in enumerate(stretches):
        tags = ways[n][0]
        both, access = directions(tags), tags.get("motor_vehicle") or tags.get("vehicle") or tags.get("access")
        same = (min(p, q), max(p, q))
        if laid[same] > 1:
            if same in spots:
                twice["same place, other points"] += long
            spots[same] = True
        for area in ("all", *(a for a in place if where[a][i])):
            t = total[area]
            t["physical"] += long
            t["directed"] += long * both
            t["oneway"] += long * (both == 1)
            t["kind:" + kind] += long
            t["slip"] += long * tags["highway"].endswith("_link")
            t["service:" + tags.get("service", "not said")] += long * (kind == "service")
            t["private"] += long * (access == "private")
            t["closed"] += long * (access == "no")
            t["limited"] += long * (access in CLOSED - {"private", "no"})
            t["not for motor vehicles"] += long * (tags.get("motor_vehicle") == "no" or tags.get("vehicle") == "no")
            t["bridge"] += long * (tags.get("bridge", "no") != "no")
            t["tunnel"] += long * (tags.get("tunnel", "no") != "no")
            t["surface known"] += long * ("surface" in tags)
            t["NH"] += long * tags.get("ref", "").upper().replace(" ", "").startswith("NH")
    return {k: {a: round(m / 1000, 1) for a, m in v.items()} for k, v in total.items()}, {k: round(v / 1000, 2) for k, v in twice.items()}, {k: round(shapely.area(v) * 110.77 * 111.32 * math.cos(math.radians(28.45)), 1) for k, v in place.items()}


def paths():
    """Footpaths and the like in the same box, asked for once and not kept: only the lengths."""
    out, shape = defaultdict(Counter), areas()["city"]
    for way in json.loads(ask(f'[out:json][timeout:120];way["highway"~"^({WALK})$"]({box()});out geom tags;'))["elements"]:
        line = [(p["lon"], p["lat"]) for p in way.get("geometry", [])]
        for a, b in zip(line, line[1:]):
            long, kind = metres(a, b), way["tags"]["highway"]
            out["all"][kind] += long
            out["city"][kind] += long * bool(shapely.contains_xy(shape, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    return {k: {a: round(m / 1000, 1) for a, m in v.items()} for k, v in out.items()}


def main():
    total, twice, size = measure(*read())
    columns = ("all", "district", "city", "engine")
    row = lambda name, key: print(f"{name:42}" + "".join(f"{total[c].get(key, 0):12,.1f}" for c in columns))
    print(f"Kilometres{'':32}" + "".join(f"{c:>12}" for c in ("whole box", "district", "city", "engine")))
    print(f"{'Area, square kilometres':42}{size['box']:12,.1f}{size['district']:12,.1f}{size['city']:12,.1f}{size['engine']:12,.1f}")
    row("PHYSICAL, every road once", "physical"), row("DIRECTED, once for each allowed direction", "directed"), row("of the physical: one-way lines", "oneway")
    for kind, name in NAMES.items():
        row("  " + name, "kind:" + kind)
    for name, key in (("slip roads (in the kinds above)", "slip"), ("tagged NH", "NH"), ("private", "private"), ("closed to all (access=no)", "closed"), ("limited (customers, permit and so on)", "limited"),
                      ("not for motor vehicles", "not for motor vehicles"), ("bridge or flyover", "bridge"), ("tunnel or underpass", "tunnel"), ("surface is known", "surface known")):
        row(name, key)
    for key in sorted(k for k in total["all"] if k.startswith("service:")):
        row("  service, " + key[8:], key)
    print("Drawn twice, left out above (km):", twice or "nothing")
    out = {"source": "OpenStreetMap, ODbL 1.0", "area_km2": size, "km": total, "drawn_twice_km": twice}
    if "--paths" in sys.argv:
        out["left_out_km"] = paths()
        print("Not in our road map:", json.dumps(out["left_out_km"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
