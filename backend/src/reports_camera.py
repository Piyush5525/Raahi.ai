"""System 2 -> System 5: suspected_closed and unusual_stop become camera reports.

A camera report is one unverified source. It cannot verify, close or reopen anything, and it never says accident.
"""
from datetime import timedelta


class CameraReporter:
    def __init__(self, config, camera_id, lat, lon, road_id=None, direction="unknown"):
        """The site is configured by hand: System 2 knows nothing about coordinates or compass directions."""
        self.repeat = timedelta(minutes=config["camera_repeat_min"])
        self.camera_id = camera_id
        self.site = {"lat": lat, "lon": lon, "road_id": road_id, "direction": direction}
        self.sent = {}  # condition -> when it was last reported

    def reports(self, result, now):
        """result: one direction of Monitor.update(); returns the report dicts that are due."""
        active = {}
        if result["status"] == "suspected_closed":
            active["suspected_closed"] = ("blockage", "closed", "suspected_closed (System 2)")
        if result["unusual_stop"]:
            zones = ", ".join(result["unusual_stop"])
            active["unusual_stop"] = ("other", "unsure", f"unusual_stop in {zones} (System 2)")
        self.sent = {k: t for k, t in self.sent.items() if k in active}  # a new episode is reported at once
        out = []
        for name, (kind, passability, note) in active.items():
            if name in self.sent and now - self.sent[name] < self.repeat:
                continue
            self.sent[name] = now
            out.append({"report_id": f"{self.camera_id}-{name}-{now.isoformat()}", "source_type": "camera",
                        "source_id": self.camera_id, "observed_at": now, "received_at": now, "type": kind,
                        "passability": passability, "vehicle_class": "all", "note": note, **self.site})
        return out
