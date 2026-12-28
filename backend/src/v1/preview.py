"""A route drawn between two hospital campuses, to look at. Not an ambulance route: no destination has a verified entrance."""
import hashlib

from api_service import Refused
from v1.roads import CFG, DATA

LABEL = "PROTOTYPE PREVIEW between campus points. Not for driving an ambulance: no entrance is verified."
KEEP_S = 3600


def map_version(path=DATA / "roads.osm"):
    """Changes when the road map is made again, so that no old route is shown."""
    return hashlib.sha1(f"{path.stat().st_mtime_ns}".encode()).hexdigest()[:8] if path.exists() else "none"


def judge(ends, names):
    """What to be told about the ends: how far the road is from the campus point."""
    limit, out = CFG["routing"], []
    for end, name in zip(ends, names):
        if end["away_m"] > limit["snap_warn_m"]:
            out.append(f"{name}: the nearest mapped road is {end['away_m']:.0f} m from the campus point.")
    return out


def preview(router, cache, a, b):
    """a, b: hospitals as v1.hospitals gives them."""
    if a["hospital_id"] == b["hospital_id"]:
        raise Refused(422, "choose two different hospitals")
    key = f"v1:preview:{map_version()}:" + ",".join(f"{h['campus'][k]}" for h in (a, b) for k in ("lat", "lon"))
    kept = cache.get(key)
    if kept:
        return kept
    answer = router.routes([(h["campus"]["lat"], h["campus"]["lon"]) for h in (a, b)], alternatives=True)
    if answer.state == "unavailable":
        raise Refused(503, answer.why)
    out = {"label": LABEL, "operational": False, "state": answer.state, "why": answer.why, "origin": a["hospital_id"], "destination": b["hospital_id"],
           "routes": [], "ends": [], "warnings": [], "times": "Calm-road times by kind of road, without traffic. Not an arrival time.", "attribution": "© OpenStreetMap contributors, ODbL 1.0"}
    if answer.ok:
        ends = answer.data["ends"]
        out.update(ends=ends, warnings=judge(ends, (a["name"], b["name"])),
                   routes=[{"distance_m": round(r.distance_m), "duration_s": round(r.duration_s), "geometry": {"type": "LineString", "coordinates": r.geometry}} for r in answer.data["routes"]])
        if any(e["away_m"] > CFG["routing"]["max_snap_m"] for e in ends):
            out.update(state="nothing", why="a campus point is too far from any mapped road", routes=[])
    cache.put(key, out, KEEP_S)
    return out
