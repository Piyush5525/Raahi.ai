"""Google Routes: distance and time only. Its terms do not allow its content on or with another map, so no line is asked for and
nothing from here is shown on MapLibre or Cesium or stored. Kept apart for a screen of its own."""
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
