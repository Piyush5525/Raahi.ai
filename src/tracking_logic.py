"""Pure logic for tracking and counting: majority vote and line crossing."""
import math
import statistics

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


def smooth(points, window=5):
    """Centred moving median of (x, y) points; removes single jumps of the box edge."""
    half = window // 2
    out = []
    for i in range(len(points)):
        near = points[max(i - half, 0):i + half + 1]
        out.append(tuple(statistics.median(p[axis] for p in near) for axis in (0, 1)))
    return out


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

    def crossed_side(self, points, min_travel):
        """+1/-1 if a whole track went from one side of the line to the other, else None.

        Compares the average of the first and last few points, so a box that
        jumps over the line and back cannot create a crossing.
        """
        k = max(1, min(5, len(points) // 2))
        start, end = (_cross(self.p1, self.p2, tuple(sum(p[axis] for p in part) / k for axis in (0, 1)))
                      / self.length for part in (points[:k], points[-k:]))
        if start * end >= 0 or abs(end - start) < min_travel:
            return None
        return 1 if end > 0 else -1

    def direction_name(self, side, labels):
        """Turn +1/-1 into a label. labels maps "down"/"up"/"left"/"right" to text."""
        normal = (-(self.p2[1] - self.p1[1]) * side, (self.p2[0] - self.p1[0]) * side)
        move = max(labels, key=lambda m: _MOVES[m][0] * normal[0] + _MOVES[m][1] * normal[1])
        return labels[move]
