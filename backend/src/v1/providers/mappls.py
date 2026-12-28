"""Mappls (MapmyIndia) from this server only: its key never goes to a screen. Numbers, no lines: its content is not drawn on other maps.

Asked: route_adv (without traffic), route_eta (the same default way with live traffic on it), distance_matrix and distance_matrix_eta, snapToRoad. route_traffic is a
product of its own that this account does not have. There is no feed of incidents or closures among the services of this account.
Addresses and answers as in Mappls' own documentation and as answered on 28 December 2026 (other/docs/MAPPLS_INTEGRATION.md).
"""
from dataclasses import replace

URL = "https://route.mappls.com/route/"
SAME_WAY = 0.03  # two answers are for the same way if their lengths differ by no more than this share


class Mappls:
    def __init__(self, web):
        self.web = web

    def _ask(self, path, points, **more):
        places = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
        return self.web.ask("GET", f"{URL}{path}/driving/{places}", params={"access_token": self.web.key or "", **more})

    def _one(self, service, a, b):
        answer = self._ask(f"direction/{service}", (a, b))
        if not answer.ok:
            return answer
        try:
            best = answer.data["routes"][0]
            return replace(answer, data={"metres": round(best["distance"]), "seconds": round(best["duration"])})
        except (KeyError, TypeError, ValueError, IndexError):
            return replace(answer, state="nothing", data=None, why="Mappls gave no way")

    def compare(self, a, b):
        """The time without and with traffic. A delay is given only if both answers are for the same way."""
        calm, busy = self._one("route_adv", a, b), self._one("route_eta", a, b)
        same = calm.ok and busy.ok and abs(calm.data["metres"] - busy.data["metres"]) <= SAME_WAY * calm.data["metres"]
        return {"provider": "mappls", "calm": calm.data, "calm_state": calm.state, "calm_why": calm.why, "traffic": busy.data, "traffic_state": busy.state,
                "traffic_why": "Mappls refuses this computer: its address must be allowed in the Mappls console" if busy.state == "refused" else busy.why,
                "comparable": same, "delay_s": busy.data["seconds"] - calm.data["seconds"] if same else None, "asked_at": busy.asked_at.isoformat(),
                "note": None if same or not (calm.ok and busy.ok) else "The two answers are for different ways, so no delay is given."}

    def matrix(self, points, traffic=False):
        """Seconds and metres between all the points, in one request."""
        answer = self._ask("dm/distance_matrix_eta" if traffic else "dm/distance_matrix", points)
        if not answer.ok:
            return answer
        try:
            return replace(answer, data={"seconds": answer.data["results"]["durations"], "metres": answer.data["results"]["distances"]})
        except (KeyError, TypeError):
            return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")

    def from_road(self, points):
        """How far the last of these places (lat, lon) is from a mapped road, in metres. No name, number or time is sent along."""
        if len(points) < 2:
            return replace(self._none(), why="at least two positions are needed")
        answer = self.web.ask("GET", URL + "movement/snapToRoad", params={"access_token": self.web.key or "", "pts": ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)})
        if not answer.ok:
            return answer
        try:
            last = answer.data["results"]["snappedPoints"][-1]
            return replace(answer, data={"away_m": round(last["distance"], 1)}) if last else replace(answer, state="nothing", data=None, why="no road near that place")
        except (KeyError, TypeError, IndexError):
            return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")

    @staticmethod
    def _none():
        from v1.providers import Answer

        return Answer("mappls", "nothing")
