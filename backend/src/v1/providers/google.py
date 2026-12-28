"""Google Routes. Its terms do not allow its content on or with another map: `plan` is for the Google map only, `routes` gives numbers
without a line. Nothing from here is stored."""
from dataclasses import replace

from v1.providers import Route

URL = "https://routes.googleapis.com/directions/v2:computeRoutes"


class GoogleRoutes:
    def __init__(self, web):
        self.web = web

    def routes(self, points, alternatives=False):
        place = lambda p: {"location": {"latLng": {"latitude": p[0], "longitude": p[1]}}}
        answer = self.web.ask("POST", URL, headers={"X-Goog-Api-Key": self.web.key or "", "X-Goog-FieldMask": "routes.duration,routes.distanceMeters"},
                              json={"origin": place(points[0]), "destination": place(points[-1]), "intermediates": [place(p) for p in points[1:-1]],
                                    "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE", "computeAlternativeRoutes": alternatives})
        if not answer.ok:
            return answer
        try:
            found = [Route("google", r["distanceMeters"], float(r["duration"].rstrip("s")), True) for r in answer.data.get("routes", [])]
        except (KeyError, TypeError, ValueError, AttributeError):
            return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")
        return replace(answer, state="ok" if found else "nothing", data=found)

    def plan(self, a, b):
        """Up to three ways with their lines and the time that traffic adds, for the Google map only."""
        place = lambda p: {"location": {"latLng": {"latitude": p[0], "longitude": p[1]}}}
        fields = "duration,staticDuration,distanceMeters,description,warnings,polyline.encodedPolyline,legs.steps.distanceMeters,legs.steps.navigationInstruction"
        answer = self.web.ask("POST", URL, headers={"X-Goog-Api-Key": self.web.key or "", "X-Goog-FieldMask": ",".join(f"routes.{f}" for f in fields.split(","))},
                              json={"origin": place(a), "destination": place(b), "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE",
                                    "computeAlternativeRoutes": True, "languageCode": "en"})
        if not answer.ok:
            return answer
        try:
            found = [{"by": [r["description"]] if r.get("description") else [], "metres": r["distanceMeters"], "seconds": seconds(r["duration"]),
                      "calm_seconds": seconds(r["staticDuration"]) if r.get("staticDuration") else None, "path": decode(r["polyline"]["encodedPolyline"]),
                      "steps": turns(r), "warnings": r.get("warnings", []), "traffic": [], "unknown_share": None, "incidents": []} for r in answer.data.get("routes", [])]
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")
        return replace(answer, state="ok" if found else "nothing", data=found)


def turns(route):
    out, metres = [], 0
    for s in (s for leg in route.get("legs") or [] for s in leg.get("steps") or []):
        how = s.get("navigationInstruction") or {}
        kind = how.get("maneuver") or ""
        if kind and kind != "DEPART":
            side = "left" if "LEFT" in kind else "right" if "RIGHT" in kind else ""
            turn = "roundabout" if "ROUNDABOUT" in kind else "uturn" if "UTURN" in kind else f"slight {side}" if side and ("SLIGHT" in kind or "RAMP" in kind or "FORK" in kind) else side or "continue"
            out.append({"m": metres, "turn": turn, "road": "", "text": (how.get("instructions") or "").split("\n")[0]})
        metres += s.get("distanceMeters") or 0
    return out


def seconds(text):
    return round(float(text.rstrip("s")))


def decode(text):
    """Google's encoded line as [[lat, lon], ...]."""
    out, place, n = [], [0, 0], 0
    while n < len(text):
        for k in (0, 1):
            value, shift = 0, 0
            while True:
                part = ord(text[n]) - 63
                n, value, shift = n + 1, value | (part & 31) << shift, shift + 5
                if part < 32:
                    break
            place[k] += ~(value >> 1) if value & 1 else value >> 1
        out.append([place[0] / 1e5, place[1] / 1e5])
    return out
