"""TomTom Traffic: speed on a road (flow) and what is reported in an area (incidents). Two services, one key and one limit.

Never stored in the database, and kept only as long as the reply's own headers allow (terms 11.4; on 28 December 2026: not at all).
"""
from dataclasses import replace
from datetime import datetime, timezone

from v1.providers import EMPTY_NOTE

FLOW = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/12/json"
INCIDENTS = "https://api.tomtom.com/traffic/services/5/incidentDetails"
FIELDS = ("{incidents{type,geometry{type,coordinates},properties{id,iconCategory,magnitudeOfDelay,events{description,code,iconCategory},startTime,"
          "endTime,from,to,length,delay,roadNumbers,timeValidity,probabilityOfOccurrence,numberOfReports,lastReportTime}}}")
KINDS = {0: "unknown", 1: "accident", 2: "fog", 3: "dangerous_conditions", 4: "rain", 5: "ice", 6: "jam", 7: "lane_closed", 8: "road_closed",
         9: "road_works", 10: "wind", 11: "flooding", 14: "broken_down_vehicle"}


def broken(answer):
    return replace(answer, state="unavailable", data=None, why="the reply did not have the expected form")


class TomTomFlow:
    def __init__(self, web):
        self.web = web

    def flow(self, lat, lon):
        answer = self.web.ask("GET", FLOW, keep_as=f"v1:tomtom:flow:{lat:.4f},{lon:.4f}",
                              params={"point": f"{lat},{lon}", "unit": "KMPH", "key": self.web.key})
        if not answer.ok:
            return answer
        try:
            d = answer.data["flowSegmentData"]
            free, now = d["freeFlowSpeed"], d["currentSpeed"]
            return replace(answer, data={
                "current_kmh": now, "free_flow_kmh": free, "congestion": round(max(0.0, 1 - now / free), 2) if free else None,
                "delay_s": max(0, d["currentTravelTime"] - d["freeFlowTravelTime"]), "confidence": d["confidence"], "road_closed": bool(d.get("roadClosure")),
                "road_class": d.get("frc"), "geometry": [[c["longitude"], c["latitude"]] for c in d["coordinates"]["coordinate"]]})
        except (KeyError, TypeError):
            return broken(answer)


class TomTomIncidents:
    def __init__(self, web):
        self.web = web

    def incidents(self, bbox):
        answer = self.web.ask("GET", INCIDENTS, keep_as="v1:tomtom:incidents:" + ",".join(str(bbox[k]) for k in ("west", "south", "east", "north")),
                              params={"bbox": f"{bbox['west']},{bbox['south']},{bbox['east']},{bbox['north']}", "fields": FIELDS, "language": "en-GB",
                                      "timeValidityFilter": "present", "key": self.web.key})
        if not answer.ok:
            return answer
        try:
            found = [{"id": p["id"], "kind": KINDS.get(p["iconCategory"], "unknown"), "delay_s": p.get("delay"), "magnitude": p.get("magnitudeOfDelay"),
                      "from": p.get("from"), "to": p.get("to"), "length_m": p.get("length"), "started_at": p.get("startTime"), "ends_at": p.get("endTime"),
                      "last_reported_at": p.get("lastReportTime"), "probability": p.get("probabilityOfOccurrence"),
                      "text": "; ".join(e["description"] for e in p.get("events") or []), "geometry": x["geometry"], "verified_by_us": False}
                     for x in answer.data["incidents"] for p in [x["properties"]]]
        except (KeyError, TypeError):
            return broken(answer)
        return replace(answer, data={"incidents": found, "note": EMPTY_NOTE})


class Feed:
    """The newest incidents, asked for again and again. Anything older than stale_after_s is not handed out at all."""

    def __init__(self, ask, stale_after_s, clock=lambda: datetime.now(timezone.utc)):
        self.ask, self.stale_after_s, self.clock = ask, stale_after_s, clock
        self.good = self.last = None

    def poll(self):
        self.last = self.ask()
        if self.last.ok:
            self.good = self.last
        return self.last

    def now(self):
        age = (self.clock() - self.good.asked_at).total_seconds() if self.good else None
        if age is None or age > self.stale_after_s:
            self.good = None
            return replace(self.last, data=None, state="unavailable" if self.last.ok else self.last.state, why=self.last.why or "the last answer is too old") if self.last else None
        return self.good

    def run(self, every_s, stop):
        """Until stop is set. After a failure it waits longer each time, up to 8 times as long."""
        wait = every_s
        while not stop.is_set():
            wait = every_s if self.poll().ok else min(wait * 2, every_s * 8)
            stop.wait(wait)
