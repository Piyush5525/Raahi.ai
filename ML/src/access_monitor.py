"""Joins camera health, evidence and rules: one update per frame, one result per second."""
import yaml

from access_evidence import CameraHealth, Direction
from access_rules import Stabiliser, ambulance_access, decide, unusual_stop
from track import ROOT

ACCESS = ROOT / "config" / "access.yaml"
ZONES = ROOT / "config" / "zones.yaml"


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class Monitor:
    def __init__(self, clip_zones, width, height, profile="normal", access=None):
        access = access or load(ACCESS)
        self.limits = access[profile]
        self.view = clip_zones["view"]
        self.health = CameraHealth(access["camera"])
        self.directions = {name: Direction(c, width, height, self.limits)
                           for name, c in clip_zones["directions"].items()}
        self.stable = {name: Stabiliser(self.limits["persist_s"]) for name in self.directions}
        self.next_report = 0.0

    def update(self, t, frame, observations, signal="unknown"):
        """Feed one frame; returns {direction: result} once a second, else None."""
        faults = self.health.update(t, frame, [o["box"] for o in observations])
        for direction in self.directions.values():
            if faults:
                direction.reset(None)  # evidence seen through a bad camera is not kept
            else:
                direction.update(t, observations)
        if t + 1e-9 < self.next_report:
            return None
        self.next_report += 1.0
        results = {}
        for name, direction in self.directions.items():
            evidence = direction.evidence(t)
            raw, why = decide(evidence, self.limits, signal, faults, self.view)
            status, reason = self.stable[name].update(t, raw, why, urgent=bool(faults))
            results[name] = {"status": status, "reason": reason, "raw_status": raw,
                             "ambulance_access": ambulance_access(status, evidence, self.limits),
                             "unusual_stop": unusual_stop(evidence, self.limits, signal, faults),
                             "signal": signal, "evidence": evidence}
        return results
