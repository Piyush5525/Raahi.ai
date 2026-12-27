"""System 2 stage 2: per-zone evidence from live tracks, and camera health.

Everything here uses the current and past frames only. Speeds are relative to the
vehicle's own box size because the cameras are uncalibrated (no km/h).
"""
import math
from collections import deque

import cv2
import numpy as np

from matching import iou
from tracking_logic import LineCounter, bottom_centre

CAR_OR_LARGER = ("car", "bus", "truck", "van")  # never two_wheeler, bicycle, auto or other


def inside(point, polygon):
    contour = np.array(polygon, np.float32)
    return cv2.pointPolygonTest(contour, (float(point[0]), float(point[1])), False) >= 0


class Direction:
    """Evidence for one travel direction: its zones, entry line and exit line."""

    def __init__(self, config, width, height, limits):
        def pixels(points):
            return [(x * width, y * height) for x, y in points]

        self.limits = limits
        self.heading = config["heading"]
        self.zones = {name: pixels(p) for name, p in config["zones"].items()}
        self.lines = {kind: pixels(config[f"{kind}_line"]) for kind in ("entry", "exit")}
        self.margin = 0.01 * height
        self.reset(None)

    def reset(self, t):
        """Forget everything, for the start or after a camera fault."""
        self.start = t
        self.counters = {k: LineCounter(*line, self.margin) for k, line in self.lines.items()}
        self.tracks = {}
        self.events = deque()  # (time, "entry" or "exit", zone, group)
        self.last_car_exit = {name: None for name in self.zones}
        self.occupied = deque()  # (time, set of occupied zones)
        self.moving = {name: [] for name in self.zones}  # last two (time, track_id) seen moving

    def zone_of(self, point):
        return next((name for name, poly in self.zones.items() if inside(point, poly)), None)

    def update(self, t, observations):
        """observations: dicts with track_id, group (majority so far) and box, for one frame."""
        limits = self.limits
        if self.start is None:
            self.start = t
        occupied = set()
        for o in observations:
            point = bottom_centre(o["box"])
            track = self.tracks.get(o["track_id"])
            if track is None:
                track = self.tracks[o["track_id"]] = {"first": t, "points": deque(), "stopped_since": None,
                                                      "origin": point}
                self._inherit(t, o, track)
            track.update(last=t, box=o["box"], group=o["group"], zone=self.zone_of(point))
            points = track["points"]
            points.append((t, point))
            while len(points) > 1 and t - points[1][0] >= limits["speed_over_s"]:
                points.popleft()
            span = t - points[0][0]
            if span >= 0.8 * limits["speed_over_s"]:  # too little history says nothing
                size = math.sqrt(max((o["box"][2] - o["box"][0]) * (o["box"][3] - o["box"][1]), 1.0))
                if math.dist(point, points[0][1]) / span / size < limits["stop_speed"]:
                    if track["stopped_since"] is None:
                        track["stopped_since"] = points[0][0]
                        # seen driving to this spot, not standing there when first seen
                        track["arrived"] = math.dist(points[0][1], track["origin"]) >= limits["arrived_sizes"] * size
                        track["had_traffic"] = any(
                            other != o["track_id"] and when >= points[0][0] - limits["recent_traffic_s"]
                            for when, other in self.moving.get(track["zone"], []))
                else:
                    track["stopped_since"] = None
                    self._moved(t, o["track_id"], track["zone"])
            if track["zone"]:
                occupied.add(track["zone"])
            self._crossings(t, o, point, track["zone"])
        self.occupied.append((t, occupied))
        horizon = t - max(limits["window_s"], limits["closed_no_exit_s"])
        while self.events and self.events[0][0] < horizon:
            self.events.popleft()
        while self.occupied and self.occupied[0][0] < t - limits["window_s"]:
            self.occupied.popleft()

    def _moved(self, t, track_id, zone):
        """Note moving traffic; vehicles already stopped in this zone now know it is in use."""
        if zone is None:
            return
        self.moving[zone] = [(t, track_id)] + [m for m in self.moving[zone] if m[1] != track_id][:1]
        for other_id, other in self.tracks.items():
            if other_id != track_id and other.get("zone") == zone and other.get("stopped_since") is not None:
                other["had_traffic"] = True

    def _inherit(self, t, o, track):
        """A stopped vehicle that gets a new ID after being hidden keeps its stop time."""
        for other in self.tracks.values():
            if other is not track and other.get("stopped_since") is not None \
                    and 0 < t - other["last"] <= self.limits["lost_grace_s"] and iou(other["box"], o["box"]) > 0.5:
                track["stopped_since"] = other["stopped_since"]
                track["had_traffic"] = other.get("had_traffic", False)
                track["origin"], track["arrived"] = other["origin"], other.get("arrived", False)
                other["stopped_since"] = None
                return

    def _crossings(self, t, o, point, zone):
        for kind, counter in self.counters.items():
            before = counter.last.get(o["track_id"])
            if counter.update(o["track_id"], point) is None:
                continue
            moved = (point[0] - before[1][0], point[1] - before[1][1])
            if moved[0] * self.heading[0] + moved[1] * self.heading[1] <= 0 or zone is None:
                continue  # wrong way, or outside every zone
            self.events.append((t, kind, zone, o["group"]))
            if kind == "exit" and o["group"] in CAR_OR_LARGER:
                self.last_car_exit[zone] = t

    def evidence(self, t):
        limits = self.limits
        observed = 0.0 if self.start is None else t - self.start
        zones = {}
        for name in self.zones:
            here = [tr for tr in self.tracks.values()
                    if tr["zone"] == name and (tr["last"] == t or (tr["stopped_since"] is not None
                                                                   and t - tr["last"] <= limits["lost_grace_s"]))]
            stops = [t - tr["stopped_since"] for tr in here if tr["stopped_since"] is not None]
            recent = [e for e in self.events if e[2] == name and e[0] > t - limits["window_s"]]
            exits = {}
            for e in recent:
                if e[1] == "exit":
                    exits[e[3]] = exits.get(e[3], 0) + 1
            last = self.last_car_exit[name]
            longest = max(stops, default=0.0)
            used = any(tr.get("had_traffic") for tr in here if tr["stopped_since"] is not None)
            # something has stood still long enough and no car-or-larger has got out since
            stuck = longest >= limits["obstruction_stop_s"] and (last is None or last < t - longest)
            zones[name] = {
                "arrivals": sum(e[1] == "entry" for e in recent),
                "exits": exits,
                "vehicles": len(here),
                "stopped": len(stops),
                "longest_stop_s": round(longest, 1),
                "occupancy": round(sum(name in z for _, z in self.occupied) / max(len(self.occupied), 1), 2),
                "since_car_exit_s": None if last is None else round(t - last, 1),
                "queued": len(stops) >= limits["queue_vehicles"],
                "obstructed": stuck and used,
                "parked_only": stuck and not used,  # never used by moving traffic: not a blockage
                "stopped_after_arriving": stuck and any(tr.get("arrived") and tr.get("had_traffic")
                                                        for tr in here if tr["stopped_since"] is not None),
            }
        started = [tr for tr in self.tracks.values()
                   if tr["first"] > t - limits["window_s"] and t - tr["last"] > 1.0]
        short = sum(tr["last"] - tr["first"] < limits["short_track_s"] for tr in started)
        share = short / len(started) if started else 0.0
        for key in [k for k, tr in self.tracks.items() if t - tr["last"] > limits["window_s"]]:
            del self.tracks[key]
        return {"time_s": round(t, 1), "observed_s": round(observed, 1), "zones": zones,
                "short_track_share": round(share, 2),
                "tracking_poor": len(started) >= limits["min_tracks_for_quality"]
                and share > limits["max_short_share"]}


class CameraHealth:
    """Frozen, dark, blurred, moved or blocked view, judged against the first good frame."""

    WIDTH = 640

    def __init__(self, limits):
        self.limits = limits
        self.reference = None  # (sharpness, textured blocks, keypoints, descriptors)
        self.previous = None
        self.since = {}  # fault -> time it started
        self.next_slow = 0.0
        self.slow = set()
        self.orb = cv2.ORB_create(1500)

    @staticmethod
    def _blocks(grey):
        h, w = (d // 16 * 16 for d in grey.shape)
        return grey[:h, :w].reshape(h // 16, 16, w // 16, 16).std(axis=(1, 3))

    def update(self, t, frame, boxes=()):
        """Return the list of faults that have lasted long enough (empty = healthy)."""
        scale = self.WIDTH / frame.shape[1]
        grey = cv2.cvtColor(cv2.resize(frame, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY)
        limits, found = self.limits, set()
        sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
        if grey.mean() < limits["dark_mean"]:
            found.add("dark")
        if sharpness < limits["blur_floor"] or \
                (self.reference and sharpness < limits["blur_ratio"] * self.reference[0]):
            found.add("blurred")
        if self.previous is not None and cv2.absdiff(grey, self.previous).mean() < limits["frozen_diff"]:
            found.add("frozen")
        self.previous = grey
        if self.reference is None and not found:
            self.reference = (sharpness, self._blocks(grey) > 10, *self.orb.detectAndCompute(grey, None))
        elif self.reference is not None and t >= self.next_slow:
            self.next_slow = t + 1.0
            self.slow = self._view_faults(grey, boxes, scale)
        found |= self.slow
        self.since = {fault: self.since.get(fault, t) for fault in found}
        return sorted(f for f, start in self.since.items() if t - start >= limits["fault_after_s"])

    def _view_faults(self, grey, boxes, scale):
        _, textured, points, descriptors = self.reference
        faults = set()
        flat_now = textured & (self._blocks(grey) < 5)
        if textured.any() and flat_now.sum() / textured.sum() > self.limits["blocked_share"]:
            faults.add("blocked")
        mask = np.full(grey.shape, 255, np.uint8)  # vehicles move; match the background only
        for box in boxes:
            x1, y1, x2, y2 = (int(v * scale) for v in box)
            mask[max(y1, 0):y2, max(x1, 0):x2] = 0
        now_points, now = self.orb.detectAndCompute(grey, mask)
        if descriptors is None or now is None or len(now) < 2:
            return faults
        pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(descriptors, now, k=2)
        good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
        if len(good) < 20:
            return faults | {"moved"}  # the view can no longer be matched
        src = np.float32([points[m.queryIdx].pt for m in good])
        dst = np.float32([now_points[m.trainIdx].pt for m in good])
        matrix, inliers = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=2.0)
        if matrix is None or inliers.sum() < 20:
            return faults | {"moved"}
        h, w = grey.shape
        corners = np.float32([[0, 0], [w, 0], [0, h], [w, h]])
        shift = np.median(np.linalg.norm(corners @ matrix[:, :2].T + matrix[:, 2] - corners, axis=1))
        if shift > self.limits["moved_share"] * w:
            faults.add("moved")
        return faults
