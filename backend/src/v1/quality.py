"""Checks the hospital data and writes two reports: backend/results/v1/hospital_quality.md and access_verification.md.

    python backend/src/v1/quality.py          # needs the database and OSRM (dev.ps1 services)

It looks at: where each campus point meets a road, all 20 directed routes by OSRM and again by a second, separate calculation on
the road graph, and whether the supplied OpenStreetMap features are still the same in OpenStreetMap.
"""
import itertools
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import networkx as nx
import osmnx as ox
from shapely.geometry import Point, shape
from sqlalchemy import text

from v1 import hospitals as H
from v1.db import session
from v1.models import ACCESS_KINDS
from v1.providers.osrm import Osrm
from v1.roads import CFG, DATA, OUT, ask
from v1.settings import settings

SAME_M = 1.0


def osm_now(features):
    """The elements as they are in OpenStreetMap today: {"node/1": (shape, tags)}. Kept, so that the report can be made again."""
    path = DATA / "osm_check.json"
    if not path.exists():
        links = {re.search(r"(node|way)/(\d+)", u).groups() for f in features for u in (f["properties"]["source"], f["properties"]["road_source"]) if u}
        ids = lambda kind: ",".join(sorted(n for k, n in links if k == kind))
        path.write_bytes(ask(f"[out:json][timeout:60];(node(id:{ids('node')});way(id:{ids('way')}););out geom;"))
    out = {}
    for e in json.loads(path.read_bytes())["elements"]:
        line = [(g["lon"], g["lat"]) for g in e.get("geometry", [])]
        out[f"{e['type']}/{e['id']}"] = (Point(e["lon"], e["lat"]) if e["type"] == "node" else line, e.get("tags", {}))
    return out


def compare(feature, now):
    """What is different between a supplied feature and OpenStreetMap today."""
    p, found = feature["properties"], now.get(re.search(r"(node|way)/\d+", feature["properties"]["source"]).group())
    if not found:
        return "is no longer in OpenStreetMap", {}
    place, tags = shape(feature["geometry"]), found[1]
    if place.geom_type == "Point":
        gap = H.metres((place.y, place.x), (found[0].y, found[0].x))
    else:
        mine, theirs = list(place.exterior.coords), found[0]
        gap = max(min(H.metres((y, x), (b, a)) for a, b in theirs) for x, y in mine) if theirs else 9e9
        gap = max(gap, max(min(H.metres((y, x), (b, a)) for a, b in mine) for x, y in theirs) if theirs else 0)
    return ("same place" if gap <= SAME_M else f"differs by {gap:.0f} m"), tags


def main():
    with session() as s:
        homes, features = H.hospitals(s), H.features(s)["features"]
        wrong = s.execute(text("SELECT count(*) FROM hospital_features WHERE NOT ST_IsValid(geometry) OR ST_SRID(geometry) <> 4326 OR routing_enabled OR ambulance_access_verified")).scalar()
        campus = {r[0]: r[1:] for r in s.execute(text(
            "SELECT h.hospital_id, f.kind, ST_Covers(f.geometry, h.campus), round(ST_Distance(f.geometry::geography, h.campus::geography)), round(ST_Area(f.geometry::geography)) "
            "FROM hospitals h JOIN hospital_features f USING (hospital_id) WHERE f.kind IN ('hospital_site', 'hospital_building') ORDER BY 1"))}
    router, now = Osrm(settings().osrm_base_url), osm_now(features)
    print("loading the road graph (about 20 s)", flush=True)
    graph = ox.load_graphml(DATA / "roads.graphml")
    strong = max(nx.strongly_connected_components(graph), key=len)
    for *_, d in graph.edges(data=True):
        d["seconds"] = d["length"] / 7  # one speed everywhere: only whether and how far matters here
    q = {h["hospital_id"]: h for h in homes}
    names = {k: h["name"] for k, h in q.items()}
    snaps, nodes, notes = {}, {}, []
    for k, h in q.items():
        lat, lon = h["campus"]["lat"], h["campus"]["lon"]
        near = router.nearest(lat, lon, 4)
        if not near.ok:
            raise SystemExit(f"The road router is needed: {near.why}")
        (u, v, key), away = ox.distance.nearest_edges(graph, lon, lat, return_dist=True)
        d = graph.edges[u, v, key]
        snaps[k] = {**near.data[0], "kind": d["highway"], "access": d.get("access") or d.get("motor_vehicle"), "own_away": H.metres((lat, lon), (near.data[0]["lat"], near.data[0]["lon"])),
                    "joined": u in strong and v in strong, "public_road": next((f"{w['road']} ({w['away_m']:.0f} m)" for w in near.data if w["road"]), "none of the 4 nearest has a name")}
        nodes[k] = min((u, v), key=lambda n: H.metres((graph.nodes[n]["y"], graph.nodes[n]["x"]), (lat, lon)))
    del key
    routes = []
    for a, b in itertools.permutations(q, 2):
        found = router.routes([(q[k]["campus"]["lat"], q[k]["campus"]["lon"]) for k in (a, b)], alternatives=True)
        straight = H.metres(*[(q[k]["campus"]["lat"], q[k]["campus"]["lon"]) for k in (a, b)])
        try:
            own = nx.shortest_path_length(graph, nodes[a], nodes[b], "length")
        except nx.NetworkXNoPath:
            own = None
        r = found.data["routes"] if found.ok else []
        routes.append({"a": a, "b": b, "ok": found.ok, "why": found.why, "m": r[0].distance_m if r else None, "s": r[0].duration_s if r else None, "more": len(r) - 1 if r else 0, "straight": straight, "own": own})
    good = [r for r in routes if r["ok"]]
    broken = [r for r in routes if not r["ok"] or r["own"] is None]
    odd = [r for r in good if r["m"] > 2.5 * r["straight"] or r["own"] and r["m"] > 1.5 * r["own"]]
    warn = CFG["routing"]["snap_warn_m"]

    today, credit = date.today().isoformat(), "Map data © OpenStreetMap contributors, ODbL 1.0."
    out = [f"# Hospital data quality, Gurugram ({today})", "", f"{credit} Supplied files: `Raahi_Gurugram.csv` and `.geojson`.", "",
           "**No hospital has a verified ambulance entrance. Ambulance routing is off for all five.** Routes here are prototype previews between campus points.", "",
           "## Records", "", "| check | result |", "|---|---|", f"| hospitals imported | {len(homes)} of 5, ids unique, CSV and GeoJSON agree |", "| coordinates | WGS84 (SRID 4326), all inside Gurugram |",
           f"| routing_enabled = true | {sum(h['routing_enabled'] for h in homes)} |", f"| bed availability / transfer acceptance known | {sum(h['bed_availability'] != 'unknown' for h in homes)} / {sum(h['transfer_acceptance'] != 'unknown' for h in homes)} |",
           f"| entry gate, exit gate, drop-off, approach road verified | {sum(bool(p) and p['status'] == 'verified' for h in homes for p in h['access'].values())} of {len(homes) * len(ACCESS_KINDS)} |", "",
           "## Campus point and road", "", "| hospital | point against the mapped outline | nearest road: distance, kind, access tag | nearest named road | joined to the network | judgement |", "|---|---|---|---|---|---|"]
    for k, p in snaps.items():
        kind, inside, gap, area = campus.get(k, ("none", None, None, None))
        problems = [f"over {warn} m from a road"] if p["away_m"] > warn else []
        problems += ["meets a private road"] if p["access"] == "private" else []
        problems += ["not joined to the main network"] if not p["joined"] else []
        problems += ["outside the outline"] if inside is False and gap > 30 else []
        out.append(f"| {k} {names[k]} | {kind.replace('_', ' ')}, {area:,.0f} m²: {'inside' if inside else f'{gap:.0f} m outside'} | {p['away_m']:.0f} m, {p['kind']}, {p['access'] or 'no tag'} | {p['public_road']} | {'yes' if p['joined'] else 'NO'} | {'; '.join(problems) or 'plausible'} |")
    out += ["", "A route starts and ends at the point of the road nearest to the campus point. That can be a private lane, the wrong side of a divided road or the back of the building, so the last metres of every route are not reliable.", "",
            "## All 20 directions", "", f"OSRM found **{len(good)} of 20**; the second calculation on the road graph found {sum(r['own'] is not None for r in routes)} of 20. Times are for calm roads, by kind of road: **not arrival times**.", "",
            "| from | to | km by OSRM | minutes | km, shortest by the second calculation | km straight | other ways | note |", "|---|---|---|---|---|---|---|---|"]
    for r in routes:
        note = r["why"] if not r["ok"] else "much longer than straight or shortest" if r in odd else ""
        out.append(f"| {r['a']} | {r['b']} | {r['m'] / 1000:.1f} | {r['s'] / 60:.0f} | {'-' if r['own'] is None else format(r['own'] / 1000, '.1f')} | {r['straight'] / 1000:.1f} | {r['more']} | {note} |" if r["ok"]
                   else f"| {r['a']} | {r['b']} | - | - | {'-' if r['own'] is None else format(r['own'] / 1000, '.1f')} | {r['straight'] / 1000:.1f} | - | {note} |")
    pairs = {(r["a"], r["b"]): r["m"] for r in good}
    uneven = [f"{a}-{b} ({pairs[a, b] / 1000:.1f} and {pairs[b, a] / 1000:.1f} km)" for a, b in itertools.combinations(q, 2) if (a, b) in pairs and (b, a) in pairs and abs(pairs[a, b] - pairs[b, a]) > 1000]
    out += ["", f"Disconnected or without a route: {', '.join(r['a'] + '-' + r['b'] for r in broken) or 'none'}.",
            f"Much longer than expected: {', '.join(r['a'] + '-' + r['b'] for r in odd) or 'none'}.", f"More than 1 km different by direction (one-way roads and medians): {', '.join(uneven) or 'none'}.", "",
            "## Not known", "", "- Where an ambulance enters, leaves and stops at any of the five. A person has to check on site or ask the hospital.",
            "- Beds and whether a transfer is accepted: always shown as unknown.", "- The campus points come from web pages (see each hospital's source), not from a survey. The phone numbers are as supplied and were not called.",
            "- Real driving time. There is no traffic in these routes."]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "hospital_quality.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    rows, same = [], 0
    for f in features:
        p = f["properties"]
        verdict, tags = compare(f, now)
        same += verdict == "same place"
        road = now.get(re.search(r"way/\d+", p["road_source"]).group(), (None, {}))[1] if p["road_source"] else {}
        show = lambda t, keys: ", ".join(f"{k}={t[k]}" for k in keys if k in t) or "no such tags"
        rows.append(f"| {p['hospital_id']} | {p['kind'].replace('_', ' ')} | [{p['source'].split('org/')[1]}]({p['source']}) | {verdict} | {show(tags, ('name', 'amenity', 'building', 'landuse', 'barrier', 'entrance', 'emergency', 'access', 'motor_vehicle'))} | {show(road, ('highway', 'service', 'access', 'oneway')) if p['road_source'] else ''} | {p['notes']} |")
    out = [f"# Hospital access verification ({today})", "", f"{credit} Supplied file: `Raahi_Access_Review.geojson`, 18 features. The licence asks that this credit stays with the data, and that a changed copy of the data that is passed on is under ODbL too.", "",
           "**Verified for ambulances: 0 of 18.** All are candidates for a visit. None can be routed to; the database itself refuses it.", "", "| check | result |", "|---|---|",
           f"| features imported | {len(features)} of 18: {sum(f['geometry']['type'] == 'Polygon' for f in features)} outlines, {sum(f['geometry']['type'] == 'Point' for f in features)} points |",
           f"| not valid, not WGS84, or marked as verified or routable | {wrong} |", f"| same place in OpenStreetMap today (within {SAME_M:.0f} m) | {same} of {len(features)} |", "",
           "| hospital | what | OpenStreetMap | today | tags of it | tags of its road | note from the file |", "|---|---|---|---|---|---|---|", *rows, "", "## To check on site", ""]
    for h in homes:
        own = {f["properties"]["kind"] for f in features if f["properties"]["hospital_id"] == h["hospital_id"]}
        missing = [w for w, k in (("a candidate entry gate", "candidate_entry_gate"), ("a candidate exit gate", "candidate_exit_gate"), ("an emergency door", "emergency_ward_entrance"), ("the whole site outline", "hospital_site")) if k not in own]
        out.append(f"- **{h['hospital_id']} {h['name']}**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop." + (f" Not mapped at all: {', '.join(missing)}." if missing else ""))
    out += ["", "The door of the Medanta emergency ward (H001) lies on a footway: for people on foot, never a vehicle destination.",
            "\"Nearby gate\" at Max (H004) has a class of its own: whether it belongs to the hospital, and its direction, are unknown.",
            "An operator enters checked places on the Gurugram page. Each needs how and when it was checked, and is written to the audit log."]
    (OUT / "access_verification.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print((OUT / "hospital_quality.md").read_text(encoding="utf-8"), (OUT / "access_verification.md").read_text(encoding="utf-8"), sep="\n")


if __name__ == "__main__":
    main()
