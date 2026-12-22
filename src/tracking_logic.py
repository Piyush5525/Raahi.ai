"""Pure logic for tracking and counting. Nothing here looks at future frames."""
import math
import statistics
from collections import deque

_MOVES = {"down": (0, 1), "up": (0, -1), "right": (1, 0), "left": (-1, 0)}


def majority_group(observations):
    """Group seen most often in a track; ties go to the higher total confidence.

    observations: iterable of (group, confidence), one per frame.
    """
    votes = {}
    for group, conf in observations:
        count, total = votes.get(group, (0, 0.0))
        votes[group] = (count + 1, total + conf)
    return max(votes, key=votes.get)


def bottom_centre(box):
    x1, _, x2, y2 = box
    return (x1 + x2) / 2, y2


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


class LineCounter:
    """Count each track once when it crosses the segment p1-p2.

    Points closer than `margin` pixels to the line are ignored, so a box that
    jitters on the line does not count. A track must be seen clearly on one
    side and then clearly on the other.
    """

    def __init__(self, p1, p2, margin):
        self.p1, self.p2, self.margin = p1, p2, margin
        self.length = math.dist(p1, p2)
        if self.length == 0:
            raise ValueError("Counting line has zero length")
        self.last = {}  # track_id -> (side, point) last seen outside the margin
        self.counted = set()

    def update(self, track_id, point):
        """Return +1 or -1 (side moved to) on the frame a track is counted, else None."""
        distance = _cross(self.p1, self.p2, point) / self.length
        if abs(distance) <= self.margin:
            return None
        side = 1 if distance > 0 else -1
        previous = self.last.get(track_id)
        self.last[track_id] = (side, point)
        if previous is None or previous[0] == side or track_id in self.counted:
            return None
        # The path must pass between the two ends, not around them.
        if _cross(previous[1], point, self.p1) * _cross(previous[1], point, self.p2) > 0:
            return None
        self.counted.add(track_id)
        return side

    def direction_name(self, side, labels):
        """Turn +1/-1 into a label. labels maps "down"/"up"/"left"/"right" to text."""
        normal = (-(self.p2[1] - self.p1[1]) * side, (self.p2[0] - self.p1[0]) * side)
        move = max(labels, key=lambda m: _MOVES[m][0] * normal[0] + _MOVES[m][1] * normal[1])
        return labels[move]


class LiveCounter:
    """Count vehicles frame by frame, using only what has been seen so far.

    Each observation is a dict with frame, track_id, group (this frame's),
    conf and box. A track is counted at most once, when its smoothed
    bottom-centre point gets clearly to the other side of the line.
    """

    SMOOTH_FRAMES = 3  # median of this frame and the two before it

    def __init__(self, p1, p2, margin, labels):
        self.line = LineCounter(p1, p2, margin)
        self.labels = labels
        self.recent = {}  # track_id -> last few bottom-centre points
        self.seen = {}    # track_id -> [(group, conf), ...] so far

    def update(self, o):
        """Return the crossing made by this observation, or None."""
        track_id = o["track_id"]
        points = self.recent.setdefault(track_id, deque(maxlen=self.SMOOTH_FRAMES))
        points.append(bottom_centre(o["box"]))
        self.seen.setdefault(track_id, []).append((o["group"], o["conf"]))
        point = tuple(statistics.median(p[axis] for p in points) for axis in (0, 1))
        side = self.line.update(track_id, point)
        if side is None:
            return None
        return {"frame": o["frame"], "track_id": track_id, "box": o["box"],
                "group": majority_group(self.seen[track_id]),
                "direction": self.line.direction_name(side, self.labels)}


def live_crossings(per_frame, counter):
    """Yield each crossing as soon as its frame has been processed.

    per_frame yields one list of observations per video frame and is read lazily.
    """
    for observations in per_frame:
        for o in observations:
            crossing = counter.update(o)
            if crossing:
                yield crossing
