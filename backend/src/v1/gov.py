"""Data of public bodies (GMDA and others): checked, imported beside our own records, and taken back again if needed.

    python backend/src/v1/gov.py check FILE MANIFEST        # reads and judges, writes nothing
    python backend/src/v1/gov.py import FILE MANIFEST --by operator
    python backend/src/v1/gov.py list
    python backend/src/v1/gov.py undo NUMBER --why "..."
    python backend/src/v1/gov.py hospitals FILE MANIFEST    # compares places with our hospitals, changes nothing

FILE: .geojson, .json, .csv, .shp or .gpkg. MANIFEST: a small YAML file about it, see other/docs/GOVERNMENT_DATA_REQUIREMENTS.md.
Off by default (config/gov_data.yaml). An import needs an open licence or the reference of a written permission.

What is imported here never changes a route, a closure, a hospital or an entrance: the database itself refuses it. It is something to look at.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import shapely
import yaml
from pyproj import CRS, Transformer
from pyproj.exceptions import CRSError
from shapely.geometry import shape

from v1.roads import CFG, ROOT

RULE = yaml.safe_load((ROOT / "config" / "gov_data.yaml").read_text(encoding="utf-8"))
KINDS = ("roads", "road_condition", "hospitals", "boundary")
SUFFIXES = (".geojson", ".json", ".csv", ".shp", ".gpkg")
# what a source may say about a road, each word as the source wrote it
SAYS = ("name", "source_id", "owner", "surface", "condition", "construction", "maintenance", "access", "diversion", "structure", "closure", "valid_from", "valid_until", "observed_on")
METRIC = Transformer.from_crs(4326, 32643, always_xy=True)  # UTM zone 43 north, for metres in Gurugram


class Wrong(ValueError):
    """The file, its manifest or the permission is not in order. Nothing was written."""


def manifest(path):
    m = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(m, dict):
        raise Wrong("the manifest is empty")
    missing = [k for k in ("name", "publisher", "kind", "source_url", "attribution", "observed_on") if not m.get(k)]
    if missing:
        raise Wrong(f"the manifest must say: {', '.join(missing)}")
    if m["kind"] not in KINDS:
        raise Wrong(f"kind must be one of {', '.join(KINDS)}")
    if not str(m["source_url"]).startswith("https://") and not str(m["source_url"]).startswith("http://"):
        raise Wrong("source_url must be a web address")
    m["observed_on"] = day(m["observed_on"])
    if not m["observed_on"] or m["observed_on"] > date.today():
        raise Wrong("observed_on must be the day the data was collected, not a day to come")
    unknown = set(m.get("fields") or {}) - set(SAYS)
    if unknown:
        raise Wrong(f"unknown fields in the manifest: {', '.join(sorted(unknown))}")
    return m


def day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def permitted(m):
    """Why this may be imported. Being able to see a map is no permission."""
    if m.get("permission_ref"):
        return f"written permission {m['permission_ref']}"
    if m.get("licence") and str(m.get("licence_url", "")).startswith("http"):
        return f"licence {m['licence']}"
    raise Wrong("no permission: give licence and licence_url of an open licence, or permission_ref of the written answer of the publisher")


# ---- reading ------------------------------------------------------------------------------

def rows_of(path, m):
    """([(properties, geometry or None)], the coordinate system that the file or its manifest names)."""
    path = Path(path)
    if path.suffix.lower() not in SUFFIXES:
        raise Wrong(f"only {', '.join(SUFFIXES)}")
    if not path.is_file():
        raise Wrong(f"no such file: {path.name}")
    if path.stat().st_size > RULE["max_mb"] * 1_000_000:
        raise Wrong(f"larger than {RULE['max_mb']} MB")
    if path.suffix.lower() in (".geojson", ".json"):
        d = json.loads(path.read_text(encoding="utf-8-sig"))
        if d.get("type") != "FeatureCollection":
            raise Wrong("not a GeoJSON FeatureCollection")
        named = (d.get("crs") or {}).get("properties", {}).get("name")
        return [(f.get("properties") or {}, f.get("geometry") and shape(f["geometry"])) for f in d["features"]], m.get("crs") or named or "EPSG:4326"
    if path.suffix.lower() == ".csv":
        c = m.get("csv") or {}
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows or not (c.get("wkt") in rows[0] or c.get("lat") in rows[0] and c.get("lon") in rows[0]):
            raise Wrong("the manifest must name the columns: csv: {lat: ..., lon: ...} or csv: {wkt: ...}")
        return [(r, place(r, c)) for r in rows], m.get("crs")
    import pyogrio  # reads Shapefile and GeoPackage

    if path.suffix.lower() == ".gpkg" and len(pyogrio.list_layers(path)) > 1 and not m.get("layer"):
        raise Wrong(f"name one layer in the manifest: {', '.join(l[0] for l in pyogrio.list_layers(path))}")
    table = pyogrio.read_dataframe(path, layer=m.get("layer"))
    shapes = list(table.geometry)
    return [({k: None if v is None or v != v else v for k, v in r.items()}, g) for r, g in zip(table.drop(columns=table.geometry.name).to_dict("records"), shapes)], m.get("crs") or (table.crs and table.crs.to_wkt())


def place(r, c):
    try:
        return shapely.from_wkt(r[c["wkt"]]) if c.get("wkt") else shapely.Point(float(r[c["lon"]]), float(r[c["lat"]]))
    except (ValueError, TypeError, KeyError, shapely.errors.ShapelyError):
        return None


def service(m, client=None):
    """All features of one layer of an ArcGIS FeatureServer or MapServer, by its documented query call. Only a host that its owner opened to us in writing."""
    import httpx

    url = urlparse(str(m.get("service_url", "")))
    if not RULE["enabled"] or not m.get("permission_ref"):
        raise Wrong("a government service is asked only with a written permission and with enabled: true")
    if url.scheme != "https" or url.hostname not in RULE["allowed_hosts"]:
        raise Wrong("this host is not in allowed_hosts")
    out, client = [], client or httpx.Client(timeout=30, follow_redirects=False)
    while True:
        reply = client.get(m["service_url"].rstrip("/") + "/query", params={"where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson", "resultOffset": len(out)})
        if reply.status_code != 200 or "features" not in (d := reply.json()):
            raise Wrong(f"the service did not give the layer ({reply.status_code}). Nothing is tried around it")
        out += [(f.get("properties") or {}, f.get("geometry") and shape(f["geometry"])) for f in d["features"]]
        if len(out) > RULE["max_features"]:
            raise Wrong("too many features")
        if not d["features"] or not (d.get("exceededTransferLimit") or (d.get("properties") or {}).get("exceededTransferLimit")):
            return out, "EPSG:4326"


# ---- judging ------------------------------------------------------------------------------

def tidy(rows, crs, m):
    """([{geometry in WGS84, properties, said, digest}], Counter of what was left out and why). Nothing is guessed: no coordinate system, no import."""
    if not crs:
        raise Wrong("the coordinate system is not known: write crs in the manifest, for example EPSG:4326 or EPSG:32643")
    try:
        crs = CRS.from_user_input(crs)
    except CRSError:
        raise Wrong("the coordinate system cannot be read") from None
    if len(rows) > RULE["max_features"]:
        raise Wrong("too many features")
    turn, out, left, seen, b = Transformer.from_crs(crs, 4326, always_xy=True), [], Counter(), set(), CFG["bbox"]
    box = shapely.box(b["west"], b["south"], b["east"], b["north"])
    want = {"roads": ("LineString", "MultiLineString"), "road_condition": ("LineString", "MultiLineString", "Point", "Polygon", "MultiPolygon"), "hospitals": ("Point", "Polygon", "MultiPolygon"), "boundary": ("Polygon", "MultiPolygon")}[m["kind"]]
    for properties, g in rows:
        if g is None or g.is_empty:
            left["no geometry"] += 1
            continue
        g = shapely.force_2d(g)
        g = shapely.transform(g, lambda xy: np.column_stack(turn.transform(xy[:, 0], xy[:, 1])))
        if not shapely.is_valid(g):
            if g.geom_type not in ("Polygon", "MultiPolygon"):
                left["geometry not valid"] += 1
                continue
            g = shapely.make_valid(g, method="structure")
            left["repaired, not left out"] += 1
        if g.geom_type not in want:
            left[f"{g.geom_type}, which is no geometry for {m['kind']}"] += 1
        elif not shapely.intersects(g, box):
            swapped = shapely.transform(g, lambda xy: xy[:, ::-1])
            left["outside our area" + (", latitude and longitude may be swapped" if shapely.intersects(swapped, box) else "")] += 1
        else:
            g = shapely.set_precision(g, 1e-7, mode="pointwise")
            digest = hashlib.sha256(shapely.normalize(g).wkb + json.dumps(properties, sort_keys=True, default=str).encode()).hexdigest()
            if digest in seen:
                left["the same record twice"] += 1
                continue
            seen.add(digest)
            said = {k: properties.get(column) for k, column in (m.get("fields") or {}).items()}
            out.append({"geometry": g, "properties": json.loads(json.dumps(properties, default=str)), "said": {k: v for k, v in said.items() if v not in (None, "")}, "digest": digest})
    return out, left


def flat(g):
    return shapely.transform(g, lambda xy: np.column_stack(METRIC.transform(xy[:, 0], xy[:, 1])))


def match(lines, ways):
    """[(share of the line that runs along OpenStreetMap roads, [way ids])]. ways: [(id, LineString in WGS84)]. Nearness and direction, never the name."""
    rule, tree_of = RULE["match"], [flat(w) for _, w in ways]
    a, b, owner = [], [], []
    for n, w in enumerate(tree_of):
        xy = shapely.get_coordinates(w)
        a.append(xy[:-1]), b.append(xy[1:]), owner.append(np.full(len(xy) - 1, n))
    if not a:
        return [(0.0, []) for _ in lines]
    a, b, owner = np.concatenate(a), np.concatenate(b), np.concatenate(owner)
    tree, turn, out = shapely.STRtree(shapely.linestrings(np.stack([a, b], axis=1))), np.arctan2(b[:, 1] - a[:, 1], b[:, 0] - a[:, 0]), []
    for line in lines:
        points, angles = [], []
        for part in shapely.get_parts(flat(line)):
            for s in np.arange(5, max(part.length, 6), 10):
                p, q = part.interpolate(max(0, s - 2)), part.interpolate(min(part.length, s + 2))
                points.append(part.interpolate(s)), angles.append(np.arctan2(q.y - p.y, q.x - p.x))
        i, j = tree.query(points, predicate="dwithin", distance=rule["near_m"])
        off = np.abs((np.asarray(angles)[i] - turn[j] + np.pi / 2) % np.pi - np.pi / 2)  # a road drawn the other way round is the same road
        good = off <= np.radians(rule["angle_deg"])
        found = Counter(owner[j[good]].tolist())
        out.append((round(len(set(i[good].tolist())) / len(points), 3), [ways[n][0] for n, k in found.most_common() if k >= 2 or len(points) < 3]))
    return out


def standing(kind, observed_on, said=(), today=None):
    """What such a record can be used for. The strongest answer is "ask somebody": never "the road is closed"."""
    today, seen = today or date.today(), day(dict(said).get("observed_on") or observed_on) or observed_on
    if (today - seen) > timedelta(days=RULE["fresh_days"][kind]):
        return "history"
    end = day(dict(said).get("valid_until") or "")
    if end and end < today:
        return "history"
    return "to be checked by an operator" if dict(said).get("closure") or dict(said).get("construction") or dict(said).get("diversion") else "for information"


# ---- hospitals ------------------------------------------------------------------------------

def words(name):
    return " ".join(sorted(set(re.sub(r"[^a-z0-9 ]", " ", (name or "").lower()).split()) - {"hospital", "hospitals", "the", "gurugram", "gurgaon", "ltd", "pvt", "limited", "private", "and"}))


def alike(a, b):
    a, b = words(a), words(b)
    if not a or not b:
        return 0.0
    return 1.0 if set(a.split()) <= set(b.split()) or set(b.split()) <= set(a.split()) else SequenceMatcher(None, a, b).ratio()


def compare_hospitals(theirs, ours):
    """(for each of ours: the best record of theirs and how far away; pairs of theirs that may be one hospital). Says, and changes nothing."""
    spot = lambda g: shapely.centroid(flat(g))
    given = [(t["said"].get("name") or "", spot(t["geometry"]), t) for t in theirs]
    out = []
    for h in ours:
        here = spot(shapely.Point(h["lon"], h["lat"]))
        near = sorted(((alike(h["name"], n), here.distance(p), n, t) for n, p, t in given), key=lambda x: (-(x[0] >= 0.7), x[1]))
        best = near[0] if near and near[0][0] >= 0.7 else None
        out.append({"hospital_id": h["hospital_id"], "name": h["name"], "found": best and best[2], "metres_apart": best and round(best[1]), "note": "a difference of centre points, not an entrance" if best else "no record with a like name"})
    twins = [(a[0], b[0], round(a[1].distance(b[1]))) for i, a in enumerate(given) for b in given[i + 1:] if a[1].distance(b[1]) <= RULE["duplicate_hospital_m"] and alike(a[0], b[0]) >= 0.7]
    return out, twins


# ---- database -------------------------------------------------------------------------------

def prepare(path, m, ways=None):
    """Everything that can be said about a file without writing: the features and a report."""
    from v1.roads import read_ways

    features, left = tidy(*(service(m) if m.get("service_url") and path is None else rows_of(path, m)), m)
    report = {"name": m["name"], "features": len(features), "left_out": dict(left), "standing": dict(Counter(standing(m["kind"], m["observed_on"], f["said"]) for f in features))}
    if m["kind"] in ("roads", "road_condition"):
        lines = [f for f in features if "Line" in f["geometry"].geom_type]
        if lines:
            ways = ways if ways is not None else [(i, shapely.LineString(xy)) for i, _, xy in read_ways()]
            for f, (share, ids) in zip(lines, match([f["geometry"] for f in lines], ways)):
                f["match_share"], f["osm_ways"] = share, ids
            long = [flat(f["geometry"]).length for f in lines]
            known = sum(n for n, f in zip(long, lines) if f["match_share"] >= RULE["match"]["least_share"])
            report.update(kilometres=round(sum(long) / 1000, 2), kilometres_on_osm_roads=round(known / 1000, 2), not_on_osm=sum(f["match_share"] < RULE["match"]["least_share"] for f in lines))
    return features, report


def save(path, m, by, features=None, report=None):
    """One dataset with its features, all or nothing. The same file twice is refused."""
    from sqlalchemy import select

    from v1.db import session
    from v1.models import AuditLog, GovDataset, GovFeature

    if not RULE["enabled"]:
        raise Wrong("importing is off: set enabled to true in backend/config/gov_data.yaml once there is a licence or a permission")
    why = permitted(m)
    if features is None:
        features, report = prepare(path, m)
    if not features:
        raise Wrong("nothing in the file can be used")
    mark = hashlib.sha256(Path(path).read_bytes() if path else "".join(sorted(f["digest"] for f in features)).encode()).hexdigest()
    with session() as s, s.begin():
        if s.scalar(select(GovDataset.id).where(GovDataset.sha256 == mark, GovDataset.status == "active")):
            raise Wrong("this file is imported already")
        d = GovDataset(name=m["name"], publisher=m["publisher"], kind=m["kind"], source_url=m["source_url"], licence=m.get("licence"), licence_url=m.get("licence_url"), permission_ref=m.get("permission_ref"),
                       attribution=m["attribution"], observed_on=m["observed_on"], imported_by=by, file_name=Path(path).name if path else None, sha256=mark, report=report)
        s.add(d)
        s.flush()
        s.add_all(GovFeature(dataset_id=d.id, digest=f["digest"], geometry=f"SRID=4326;{f['geometry'].wkt}", properties=f["properties"], said={k: str(v) for k, v in f["said"].items()},
                             match_share=f.get("match_share"), osm_ways=f.get("osm_ways"), observed_on=day(f["said"].get("observed_on") or "") or m["observed_on"]) for f in features)
        s.add(AuditLog(actor=by, role="operator", action="gov_import", target_type="gov_dataset", target_id=str(d.id), detail={"why": why, "features": len(features)}))
        return d.id


def undo(number, by, why):
    """The dataset is out of use, and its records are kept, so that an undo can itself be looked at."""
    from v1.db import session
    from v1.models import AuditLog, GovDataset

    if not why.strip():
        raise Wrong("say why")
    with session() as s, s.begin():
        d = s.get(GovDataset, number)
        if not d or d.status != "active":
            raise Wrong("no such dataset in use")
        d.status, d.withdrawn_at, d.withdrawn_why = "withdrawn", datetime.now(timezone.utc), why.strip()
        s.add(AuditLog(actor=by, role="operator", action="gov_undo", target_type="gov_dataset", target_id=str(number), detail={"why": why.strip()}))


def datasets():
    from sqlalchemy import select

    from v1.db import session
    from v1.models import GovDataset

    with session() as s:
        return [{"id": d.id, "name": d.name, "publisher": d.publisher, "kind": d.kind, "status": d.status, "observed_on": d.observed_on.isoformat(), "imported_at": d.imported_at.isoformat(), "attribution": d.attribution,
                 "licence": d.licence, "permission_ref": d.permission_ref, "verification": d.verification, "standing": standing(d.kind, d.observed_on), "report": d.report} for d in s.scalars(select(GovDataset).order_by(GovDataset.id))]


def main():
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument("what", choices=("check", "import", "list", "undo", "hospitals"))
    asked.add_argument("rest", nargs="*")
    asked.add_argument("--by", default="local operator"), asked.add_argument("--why", default="")
    a = asked.parse_args()
    try:
        if a.what == "list":
            found = datasets()
            print(json.dumps(found, indent=1, ensure_ascii=False) if found else "no government data is imported")
        elif a.what == "undo":
            undo(int(a.rest[0]), a.by, a.why)
            print("out of use; the records are kept")
        else:
            m = manifest(a.rest[1])
            features, report = prepare(a.rest[0], m)
            if a.what == "hospitals":
                from v1.hospitals import read_hospitals

                same, twins = compare_hospitals(features, read_hospitals())
                report.update(ours=same, may_be_one_hospital=twins)
            print(json.dumps(report, indent=1, ensure_ascii=False, default=str))
            if a.what == "import":
                print("imported as number", save(a.rest[0], m, a.by, features, report))
            else:
                print("Nothing was written." + ("" if RULE["enabled"] else " Importing is off."))
    except (Wrong, IndexError) as error:
        raise SystemExit(f"Stopped: {error or 'something is missing on the command line'}")


if __name__ == "__main__":
    main()
