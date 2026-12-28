"""Routes on our own OpenStreetMap roads, by the OSRM router in Docker. No traffic: times are what the road kinds suggest."""
from dataclasses import replace

import httpx

from v1.providers import Answer, Route

DRIVE = ("https://www.openstreetmap.org/copyright", "Map data (c) OpenStreetMap contributors, ODbL 1.0")


class Osrm:
    def __init__(self, base, transport=None):
        self.client = httpx.Client(base_url=base, timeout=httpx.Timeout(5, connect=2), transport=transport)

    def _get(self, path, **params):
        try:
            reply = self.client.get(path, params=params)
            data = reply.json()
        except (httpx.HTTPError, ValueError) as error:
            return Answer("osrm", "unavailable", why=f"the road router is not running ({type(error).__name__})")
        if data.get("code") in ("NoRoute", "NoSegment"):
            return Answer("osrm", "nothing", why={"NoRoute": "no way by road between these places", "NoSegment": "no road near one of these places"}[data["code"]])
        return Answer("osrm", "ok", data) if data.get("code") == "Ok" else Answer("osrm", "unavailable", why="the road router could not answer")

    def nearest(self, lat, lon, number=1):
        answer = self._get(f"/nearest/v1/driving/{lon},{lat}", number=number)
        return replace(answer, data=[{"lat": w["location"][1], "lon": w["location"][0], "away_m": round(w["distance"], 1), "road": w["name"], "nodes": w.get("nodes", [])}
                                     for w in answer.data["waypoints"]]) if answer.ok else answer

    def routes(self, points, alternatives=False):
        """points: [(lat, lon), ...]. data: {"routes": [Route], "ends": [where each place met a road]}."""
        answer = self._get("/route/v1/driving/" + ";".join(f"{lon},{lat}" for lat, lon in points), overview="full", geometries="geojson",
                           alternatives=str(alternatives).lower(), steps="false")
        if not answer.ok:
            return answer
        return replace(answer, data={
            "routes": [Route("osrm", r["distance"], r["duration"], False, r["geometry"]["coordinates"]) for r in answer.data["routes"]],
            "ends": [{"lat": w["location"][1], "lon": w["location"][0], "away_m": round(w["distance"], 1), "road": w["name"]} for w in answer.data["waypoints"]]})
