"""Mapbox Directions with traffic, for the Mapbox map only. Nothing from here is stored.

What Mapbox knows of the traffic is given for each stretch; "unknown" stays unknown and is never taken for a clear road.
"""
from dataclasses import replace

URL = "https://api.mapbox.com/directions/v5/mapbox/driving-traffic/"
LEVELS = ("low", "moderate", "heavy", "severe")


def runs(values):
    """[(from, to, value)] of equal neighbours; a stretch from point `from` to point `to`."""
    out = []
    for n, value in enumerate(values):
        if out and out[-1][2] == value:
            out[-1][1] = n + 1
        else:
            out.append([n, n + 1, value])
    return out


class MapboxRoutes:
    def __init__(self, web):
        self.web = web

    def plan(self, a, b, around=()):
        """a, b: (lat, lon). around: up to 10 points (lat, lon) that the way must not touch."""
        more = {"exclude": ",".join(f"point({lon:.6f} {lat:.6f})" for lat, lon in around[:10])} if around else {}
        answer = self.web.ask("GET", URL + ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in (a, b)), params={
            "access_token": self.web.key or "", "alternatives": "true", "geometries": "geojson", "overview": "full", "steps": "true", "language": "en",
            "annotations": "congestion,maxspeed,closure,distance", **more})
        if not answer.ok:
            return answer
        try:
            found = [self._route(r) for r in answer.data.get("routes", [])]
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")
        return replace(answer, state="ok" if found else "nothing", data=found, why="" if found else "Mapbox found no way")

    def _route(self, r):
        leg = r["legs"][0]
        notes, path = leg.get("annotation", {}), [[lat, lon] for lon, lat in r["geometry"]["coordinates"]]
        level = [c if c in LEVELS else "unknown" for c in notes.get("congestion") or ["unknown"] * (len(path) - 1)]
        for shut in leg.get("closures", []):
            for n in range(shut["geometry_index_start"], min(shut["geometry_index_end"], len(level))):
                level[n] = "closed"
        far = notes.get("distance") or [1] * len(level)
        measured = bool(notes.get("congestion") and notes.get("distance"))  # without both, a share would be a guess
        limits = notes.get("maxspeed") or []
        return {"by": [w for w in leg.get("summary", "").split(", ") if w], "metres": round(r["distance"]), "seconds": round(r["duration"]),
                "steps": self._steps(leg), "calm_seconds": round(r["duration_typical"]) if r.get("duration_typical") else None, "path": path, "warnings": [],
                "traffic": [{"from": x, "to": y, "level": kind} for x, y, kind in runs(level)],
                "unknown_share": round(sum(d for d, c in zip(far, level) if c == "unknown") / (sum(far) or 1), 3),
                "jam_share": round(sum(d for d, c in zip(far, level) if c in ("heavy", "severe")) / (sum(far) or 1), 3),
                "coverage_measured": measured,
                "limits_known_share": round(sum(not m.get("unknown") and "speed" in m for m in limits) / len(limits), 3) if limits else None,
                "incidents": [self._incident(i, path) for i in leg.get("incidents", [])]}

    @staticmethod
    def _steps(leg):
        out, metres = [], 0.0
        for s in leg.get("steps") or []:
            how = s.get("maneuver") or {}
            if how.get("type") not in ("depart", "arrive"):
                kind, side = how.get("type") or "", how.get("modifier") or "straight"
                turn = "roundabout" if kind in ("roundabout", "rotary") else "continue" if side == "straight" else side
                out.append({"m": round(metres), "turn": turn, "road": s.get("name") or "", "text": how.get("instruction") or ""})
            metres += s.get("distance") or 0
        return out

    @staticmethod
    def _incident(i, path):
        a, b = i.get("geometry_index_start", 0), i.get("geometry_index_end", 0)
        return {"id": f"mapbox:{i['id']}", "source": "Mapbox", "category": i.get("type") or "unknown", "severity": i.get("impact"), "closed": bool(i.get("closed")),
                "description": i.get("long_description") or i.get("description") or "", "geometry": path[a:b + 1] or [path[min(a, len(path) - 1)]],
                "created_at": i.get("creation_time"), "starts_at": i.get("start_time"), "ends_at": i.get("end_time"), "verified_by_us": False}
