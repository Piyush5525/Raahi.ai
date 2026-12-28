"""The five Gurugram hospitals and what OpenStreetMap shows around them: import, reading, and the operator's checks.

    python backend/src/v1/hospitals.py import     # backend/data/hospitals/*.csv, *.geojson, *.xlsx -> database. Can be repeated.

Three things stay apart: the campus point (never an entrance), the mapped features (for review, never routed), and the
access points that an operator entered and verified.
"""
import csv
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shapely import wkt
from shapely.geometry import shape
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert

from api_service import Refused
from v1.db import session
from v1.models import ACCESS_KINDS, AuditLog, Hospital, HospitalAccess, HospitalBoundary, HospitalFeature
from v1.roads import CFG, ROOT

FILES = ROOT / "data" / "hospitals"
OSM_CREDIT = "© OpenStreetMap contributors, ODbL 1.0"
KIND = {"hospital_site": "hospital_site", "building_only": "hospital_building", "possible_enclosure": "possible_enclosure",
        "inbound_gate_candidate": "candidate_entry_gate", "outbound_gate_candidate": "candidate_exit_gate", "nearby_gate": "nearby_gate",
        "emergency_ward_door": "emergency_ward_entrance", "road_footway_junction": "service_road_junction", "driveway_end": "driveway_endpoint"}
ON_FOOT = ("emergency_ward_entrance",)
FOOT_M = 5  # ASSUMPTION: a vehicle point this near to a door for people on foot is taken for that door
FAR_M = 1500  # ASSUMPTION: a gate further than this from its campus is a slip
WEB = re.compile(r"https?://[^\s\"'<>]+")
TEXTS = ("address", "contact_phone", "contact_type", "emergency_phone", "published_service", "contact_url", "service_url", "campus_source_url", "extra_source_url",
         "gate_status", "access_notes", "bed_availability", "transfer_acceptance")
FILLED_LATER = ("entry_gate", "entry_lat", "entry_lon", "exit_gate", "exit_lat", "exit_lon", "emergency_dropoff_lat", "emergency_dropoff_lon",
                "approach_road", "verification_source", "verified_on", "boundary_geojson")


class Wrong(ValueError):
    """The files are not as expected. Nothing was imported."""


def inside(lat, lon):
    b = CFG["bbox"]
    return b["south"] <= lat <= b["north"] and b["west"] <= lon <= b["east"]


def metres(a, b):
    return math.hypot((a[0] - b[0]) * 111_320, (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0])))


def read_hospitals(folder=FILES):
    """The rows of the CSV, checked, and against the GeoJSON. All problems at once."""
    with (folder / "Raahi_Gurugram.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    marks = json.loads((folder / "Raahi_Gurugram.geojson").read_text(encoding="utf-8-sig"))
    problems, out = [], {}
    needed = {"hospital_id", "hospital_name", "campus_lat", "campus_lon", "routing_enabled", "reviewed_on", *TEXTS, *FILLED_LATER}
    if not rows or needed - set(rows[0]):
        raise Wrong(f"columns missing in the CSV: {sorted(needed - set(rows[0] if rows else ()))}")
    for r in rows:
        who = r["hospital_id"].strip()
        try:
            lat, lon = float(r["campus_lat"]), float(r["campus_lon"])
            day = date.fromisoformat(r["reviewed_on"]) if r["reviewed_on"] else None
        except ValueError:
            problems.append(f"{who}: a coordinate or date cannot be read")
            continue
        if not re.fullmatch(r"H\d{3}", who) or who in out:
            problems.append(f"{who or '(empty)'}: hospital_id is wrong or used twice")
        if not inside(lat, lon):
            problems.append(f"{who}: the campus is outside Gurugram (swapped coordinates?)")
        if r["routing_enabled"].strip().lower() != "false":
            problems.append(f"{who}: routing_enabled must be False: nothing here is verified")
        problems += [f"{who}: {k} is not a web address" for k in TEXTS if k.endswith("_url") and r[k] and not WEB.fullmatch(r[k].strip())]
        # gate columns that are filled in one day are not taken over silently: a person has to verify them on the screen
        problems += [f"{who}: {k} is filled in; enter it on the operator's screen instead" for k in FILLED_LATER if r[k].strip()]
        out[who] = dict(hospital_id=who, name=r["hospital_name"].strip(), lat=lat, lon=lon, reviewed_on=day, source_file="Raahi_Gurugram.csv",
                        **{k: r[k].strip() or None for k in TEXTS})
    seen = {}
    for f in marks["features"]:
        p, (lon, lat) = f["properties"], f["geometry"]["coordinates"]
        seen[p["hospital_id"]] = (p["hospital_name"], lat, lon)
        if p.get("point_type") != "campus_only" or p.get("routing_enabled") is not False:
            problems.append(f"{p['hospital_id']}: the GeoJSON point is not marked campus_only and routing_enabled false")
    if seen != {k: (h["name"], h["lat"], h["lon"]) for k, h in out.items()}:
        problems.append("the CSV and the GeoJSON do not name the same hospitals at the same places")
    if problems:
        raise Wrong("; ".join(problems))
    return list(out.values())


def read_features(hospitals, folder=FILES):
    whole = json.loads((folder / "Raahi_Access_Review.geojson").read_text(encoding="utf-8-sig"))
    crs = (whole.get("crs") or {}).get("properties", {}).get("name", "CRS84")
    problems, out, seen = [], [], set()
    if not re.search(r"CRS84|4326", crs):
        problems.append(f"the coordinates are not WGS84 but {crs}")
    if "OpenStreetMap" not in whole.get("attribution", ""):
        problems.append("the OpenStreetMap attribution is missing")
    names = {h["hospital_id"]: h for h in hospitals}
    for i, f in enumerate(whole["features"], 1):
        p, place = f["properties"], shape(f["geometry"])
        what = f"feature {i} ({p.get('hospital_id')}, {p.get('feature_type')})"
        kind, home = KIND.get(p.get("feature_type")), names.get(p.get("hospital_id"))
        if not kind or not home:
            problems.append(f"{what}: unknown hospital or type")
            continue
        if place.geom_type != ("Polygon" if kind in ("hospital_site", "hospital_building", "possible_enclosure") else "Point") or place.is_empty or not place.is_valid:
            problems.append(f"{what}: the shape is wrong or not valid")
            continue
        (x0, y0, x1, y1), middle = place.bounds, place.representative_point()
        if not (inside(y0, x0) and inside(y1, x1)) or metres((middle.y, middle.x), (home["lat"], home["lon"])) > FAR_M:
            problems.append(f"{what}: it lies outside Gurugram or far from its hospital")
        if p.get("routing_enabled") is not False or p.get("ambulance_access_verified") is not False:
            problems.append(f"{what}: must have routing_enabled=false and ambulance_access_verified=false")
        if not re.fullmatch(r"https://www\.openstreetmap\.org/(node|way|relation)/\d+", p.get("source", "")):
            problems.append(f"{what}: the source is not an OpenStreetMap link")
        if (p["hospital_id"], p.get("source"), kind) in seen:
            problems.append(f"{what}: is there twice")
        seen.add((p["hospital_id"], p.get("source"), kind))
        out.append(dict(hospital_id=p["hospital_id"], kind=kind, original_type=p["feature_type"], geometry=f"SRID=4326;{wkt.dumps(place, trim=True)}", source=p["source"],
                        road_source=p.get("road_source"), reviewed_on=date.fromisoformat(p["reviewed_on"]), notes=p.get("notes"), attribution=OSM_CREDIT))
    if problems:
        raise Wrong("; ".join(problems))
    return out


def load(s, folder=FILES):
    """Everything or nothing, inside the caller's transaction. Never touches what an operator entered. -> counts"""
    hospitals = read_hospitals(folder)
    features = read_features(hospitals, folder)
    new = {"hospitals": 0, "features": 0}
    created = text("(xmax = 0)")  # true for a row that was not there before
    for h in hospitals:
        row = {k: v for k, v in h.items() if k not in ("lat", "lon")} | {"campus": f"SRID=4326;POINT({h['lon']} {h['lat']})"}
        new["hospitals"] += s.execute(insert(Hospital).values(**row).on_conflict_do_update(
            index_elements=["hospital_id"], set_={k: v for k, v in row.items() if k != "hospital_id"} | {"imported_at": func.now()}).returning(created)).scalar()
    for f in features:
        new["features"] += s.execute(insert(HospitalFeature).values(**f).on_conflict_do_update(
            index_elements=["hospital_id", "source", "kind"], set_={k: v for k, v in f.items() if k not in ("hospital_id", "source", "kind")} | {"imported_at": func.now()})
            .returning(created)).scalar()
    s.add(AuditLog(actor="import", role="system", action="hospitals_imported", target_type="files", target_id="Raahi_Gurugram, Raahi_Access_Review",
                   detail={"rows": len(hospitals), "features": len(features), "new": dict(new)}))
    return {"hospitals": len(hospitals), "features": len(features), "new_hospitals": new["hospitals"], "new_features": new["features"]}


# ---- reading -----------------------------------------------------------------

LATLON = lambda c: (func.ST_Y(c).label("lat"), func.ST_X(c).label("lon"))


def plain(row, leave=()):
    return {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in row._mapping.items() if k not in leave}


def access_of(s, hospital_id=None):
    a = HospitalAccess
    query = select(a.hospital_id, a.kind, *LATLON(a.location), a.label, a.status, a.from_feature, a.verification_source, a.verified_on, a.notes, a.restrictions, a.emergency_access, a.version)
    out = {}
    for row in s.execute(query.where(a.hospital_id == hospital_id) if hospital_id else query):
        out.setdefault(row.hospital_id, {})[row.kind] = plain(row, ("hospital_id",))
    return out


def hospitals(s, search="", near=None, within_m=None):
    """Every hospital with its campus and its access points, each field on its own; None where nobody has checked."""
    h = Hospital
    columns = [c for c in h.__table__.columns if c.name not in ("campus", "imported_at")]
    query = select(*columns, *LATLON(h.campus)).order_by(h.hospital_id)
    if search.strip():
        for word in re.split(r"\s+", search.strip()):
            query = query.where(func.concat_ws(" ", h.hospital_id, h.name, h.address).icontains(word, autoescape=True))
    if near:
        here = func.Geography(func.ST_SetSRID(func.ST_MakePoint(near[1], near[0]), 4326))
        away = func.ST_Distance(func.Geography(h.campus), here)
        query = query.add_columns(func.round(away).label("straight_line_m")).order_by(None).order_by(away)
        if within_m:
            query = query.where(func.ST_DWithin(func.Geography(h.campus), here, within_m))
    points, out = access_of(s), []
    for row in s.execute(query):
        item = plain(row, ("lat", "lon"))
        if "straight_line_m" in item:
            item["straight_line_m"] = int(item["straight_line_m"])
        found = points.get(row.hospital_id, {})
        out.append({**item, "campus": {"lat": row.lat, "lon": row.lon, "note": "Where the campus is. Not an entrance."},
                    "access": {k: found.get(k) for k in ACCESS_KINDS}, "ambulance_routing": "disabled: no verified ambulance access"})
    return out


def features(s, hospital_id=None):
    """GeoJSON of the mapped features, with their credit."""
    f = HospitalFeature
    query = select(f, func.ST_AsGeoJSON(f.geometry, 7).label("shape"), Hospital.name).join(Hospital).order_by(f.hospital_id, f.id)
    rows = s.execute(query.where(f.hospital_id == hospital_id) if hospital_id else query)
    return {"type": "FeatureCollection", "attribution": OSM_CREDIT, "license": "https://opendatacommons.org/licenses/odbl/1-0/", "features": [
        {"type": "Feature", "id": x.id, "geometry": json.loads(place), "properties": {
            "id": x.id, "hospital_id": x.hospital_id, "hospital_name": name, "kind": x.kind, "original_type": x.original_type, "source": x.source, "road_source": x.road_source,
            "reviewed_on": x.reviewed_on.isoformat() if x.reviewed_on else None, "notes": x.notes, "routing_enabled": x.routing_enabled,
            "ambulance_access_verified": x.ambulance_access_verified, "on_foot_only": x.kind in ON_FOOT}} for x, place, name in rows]}


# ---- the operator's checks ----------------------------------------------------

def check_access(s, router, who, hospital_id, kind, *, status, lat=None, lon=None, label=None, source=None, verified_on=None, notes=None, from_feature=None, version=0, restrictions=None, emergency_access=None, today=None):
    """Enter, correct, verify or reject one access point. Nothing here switches ambulance routing on. -> (the row, warnings)"""
    name, role = who
    if role != "operator":
        raise Refused(403, "only an operator may change hospital access")
    if kind not in ACCESS_KINDS:
        raise Refused(422, "unknown kind of access")
    home = s.execute(select(*LATLON(Hospital.campus)).where(Hospital.hospital_id == hospital_id)).first()
    if not home:
        raise Refused(404, "no such hospital")
    if (lat is None) != (lon is None):
        raise Refused(422, "give both latitude and longitude, or neither")
    warnings = []
    if kind == "approach_road" and status != "rejected" and not (label or "").strip():
        raise Refused(422, "give the name of the approach road")
    if kind != "approach_road" and status != "rejected" and lat is None:
        raise Refused(422, "give the place of this access point")
    if status == "verified" and (not (source or "").strip() or not verified_on or verified_on > (today or date.today())):
        raise Refused(422, "to verify, say how it was checked and on which day (not in the future)")
    if from_feature is not None:
        its = s.get(HospitalFeature, from_feature)
        if not its or its.hospital_id != hospital_id:
            raise Refused(422, "that mapped feature belongs to another hospital")
        if its.kind in ON_FOOT:
            raise Refused(422, "that is a door for people on foot, not a place for a vehicle")
    if lat is not None:
        if not inside(lat, lon) or metres((lat, lon), home) > FAR_M:
            raise Refused(422, "that place is not at this hospital")
        here = func.Geography(func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326))
        if s.execute(select(HospitalFeature.id).where(HospitalFeature.kind.in_(ON_FOOT), func.ST_DWithin(func.Geography(HospitalFeature.geometry), here, FOOT_M))).first():
            raise Refused(422, "that is a door for people on foot, not a place for a vehicle")
        road = router.nearest(lat, lon)
        if not road.ok:
            warnings.append("The nearest road could not be checked.")
        elif road.data[0]["away_m"] > 30:
            warnings.append(f"The nearest mapped road is {road.data[0]['away_m']:.0f} m away.")
    old = s.execute(select(HospitalAccess).where(HospitalAccess.hospital_id == hospital_id, HospitalAccess.kind == kind).with_for_update()).scalar()
    if (old.version if old else 0) != version:
        raise Refused(409, "somebody else changed this in the meantime; look again")
    before = {"status": old.status, "version": old.version} if old else None
    if old is None:
        old = HospitalAccess(hospital_id=hospital_id, kind=kind)
        s.add(old)
    old.location = f"SRID=4326;POINT({lon} {lat})" if lat is not None else None
    old.label, old.status, old.from_feature, old.notes = (label or "").strip() or None, status, from_feature, (notes or "").strip() or None
    old.restrictions, old.emergency_access = (restrictions or "").strip() or None, emergency_access
    old.verification_source, old.verified_by, old.verified_on = (source.strip(), name, verified_on) if status == "verified" else ((source or "").strip() or None, None, None)
    old.version, old.updated_at = version + 1, func.now()
    s.add(AuditLog(actor=name, role=role, action=f"access_{status}", target_type="hospital_access", target_id=f"{hospital_id}/{kind}",
                   detail={"before": before, "lat": lat, "lon": lon, "label": old.label, "source": source, "version": version + 1}))
    s.flush()
    return access_of(s, hospital_id)[hospital_id][kind], warnings


EDGES = ("hospital_site", "possible_enclosure")


def boundaries(s):
    """{hospital_id, status, geometry as GeoJSON, ...} of every boundary that a person has judged."""
    b = HospitalBoundary
    rows = s.execute(select(b.hospital_id, b.status, b.from_feature, b.verification_source, b.verified_on, b.notes, b.version, func.ST_AsGeoJSON(b.geometry, 7).label("shape")).order_by(b.hospital_id))
    return [{**plain(row, ("shape",)), "geometry": json.loads(row.shape)} for row in rows]


def check_boundary(s, who, hospital_id, *, status, from_feature, source, verified_on, notes=None, version=0, today=None):
    """An operator says that a mapped outline is, or is not, the edge of the hospital's grounds. It never lets anything be routed."""
    name, role = who
    if role != "operator":
        raise Refused(403, "only an operator may judge a boundary")
    its = s.get(HospitalFeature, from_feature)
    if not its or its.hospital_id != hospital_id or its.kind not in EDGES:
        raise Refused(422, "choose the mapped outline of this hospital")
    if not source.strip() or verified_on > (today or date.today()):
        raise Refused(422, "say how it was checked and on which day (not in the future)")
    old = s.get(HospitalBoundary, hospital_id, with_for_update=True)
    if (old.version if old else 0) != version:
        raise Refused(409, "somebody else changed this in the meantime; look again")
    if old is None:
        old = HospitalBoundary(hospital_id=hospital_id)
        s.add(old)
    old.geometry, old.from_feature, old.status = its.geometry, from_feature, status
    old.verification_source, old.verified_by, old.verified_on, old.notes = source.strip(), name, verified_on, (notes or "").strip() or None
    old.version, old.updated_at = version + 1, func.now()
    s.add(AuditLog(actor=name, role=role, action=f"boundary_{status}", target_type="hospital_boundary", target_id=hospital_id, detail={"feature": from_feature, "source": source, "version": version + 1}))
    s.flush()
    return next(b for b in boundaries(s) if b["hospital_id"] == hospital_id)


if __name__ == "__main__":
    try:
        with session() as s, s.begin():
            print(load(s))
    except Wrong as error:
        raise SystemExit(f"Nothing imported: {error}")
