"""Clean up tracks after ByteTrack: merge double tracks, rejoin broken ones.

A "track" here is {frame: observation}; an observation is a dict with
frame, track_id, group, conf and box. All thresholds are fixed up front.
"""
import math

from matching import iou
from tracking_logic import bottom_centre

SMALL_GROUPS = {"two_wheeler", "bicycle"}

MERGE_IOU = 0.7          # "heavy" overlap in one frame
MERGE_FRACTION = 0.6     # share of the common frames that must overlap heavily
MERGE_MIN_FRAMES = 10    # "many" common frames

MAX_GAP_SECONDS = 1.0    # longest hole a rejoin may bridge
MIN_PIECE_FRAMES = 3     # needed to estimate a velocity
VELOCITY_FRAMES = 10
MAX_MISS = 0.5           # predicted position error, as a fraction of box size
MAX_MISS_STILL = 0.25    # stricter when neither piece is moving
STILL_SPEED = 0.01       # box sizes per frame
MIN_COSINE = 0.7         # directions within about 45 degrees
MAX_AREA_RATIO = 2.0


def group_tracks(observations):
    tracks = {}
    for o in observations:
        tracks.setdefault(o["track_id"], {})[o["frame"]] = o
    return tracks


def flatten(tracks):
    return sorted((o for t in tracks.values() for o in t.values()), key=lambda o: (o["frame"], o["track_id"]))


def _group(track):
    return next(iter(track.values()))["group"]


def _total_conf(track):
    return sum(o["conf"] for o in track.values())


def _heavy_frames(a, b):
    """Number of common frames with heavy overlap, or 0 if the pair should not merge."""
    group_a, group_b = _group(a), _group(b)
    # Only different groups, and never a two-wheeler or bicycle into a larger vehicle.
    if group_a == group_b or (group_a in SMALL_GROUPS) != (group_b in SMALL_GROUPS):
        return 0
    common = a.keys() & b.keys()
    if len(common) < MERGE_MIN_FRAMES:
        return 0
    heavy = sum(iou(a[f]["box"], b[f]["box"]) >= MERGE_IOU for f in common)
    return heavy if heavy >= MERGE_FRACTION * len(common) else 0


def merge_cross_group(observations):
    """One vehicle tracked twice under two groups -> one track.

    The group with the higher total confidence wins. Returns (observations, merges).
    """
    tracks = group_tracks(observations)
    pairs = [(a, b) for a in tracks for b in tracks if a < b and _heavy_frames(tracks[a], tracks[b])]
    pairs.sort(key=lambda p: (-_heavy_frames(tracks[p[0]], tracks[p[1]]), p))
    alias, merges = {}, []
    for a, b in pairs:
        while a in alias:
            a = alias[a]
        while b in alias:
            b = alias[b]
        if a == b or not _heavy_frames(tracks[a], tracks[b]):  # re-check after earlier merges
            continue
        winner, loser = sorted((a, b), key=lambda i: -_total_conf(tracks[i]))
        group = _group(tracks[winner])
        merges.append({"kept": winner, "removed": loser, "group": group, "removed_group": _group(tracks[loser])})
        for frame, o in tracks.pop(loser).items():
            tracks[winner].setdefault(frame, {**o, "track_id": winner, "group": group})
        alias[loser] = winner
    return flatten(tracks), merges


def _velocity(points):
    """Mean movement per frame of [(frame, (x, y)), ...]."""
    (f0, p0), (f1, p1) = points[0], points[-1]
    return (p1[0] - p0[0]) / (f1 - f0), (p1[1] - p0[1]) / (f1 - f0)


def rejoin_error(a, b, fps):
    """How well track b continues track a: position error / box size, or None if it does not."""
    if len(a) < MIN_PIECE_FRAMES or len(b) < MIN_PIECE_FRAMES or _group(a) != _group(b):
        return None
    end, start = max(a), min(b)
    gap = start - end
    if not 0 < gap <= MAX_GAP_SECONDS * fps:
        return None
    box_a, box_b = a[end]["box"], b[start]["box"]
    area_a, area_b = ((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in (box_a, box_b))
    if not 1 / MAX_AREA_RATIO <= area_a / area_b <= MAX_AREA_RATIO:
        return None
    size = math.sqrt(area_a)
    va = _velocity([(f, bottom_centre(a[f]["box"])) for f in sorted(a)[-VELOCITY_FRAMES:]])
    vb = _velocity([(f, bottom_centre(b[f]["box"])) for f in sorted(b)[:VELOCITY_FRAMES]])
    speed_a, speed_b = math.hypot(*va), math.hypot(*vb)
    moving_a, moving_b = speed_a > STILL_SPEED * size, speed_b > STILL_SPEED * size
    if moving_a != moving_b:
        return None
    last, first = bottom_centre(box_a), bottom_centre(box_b)
    if moving_a:
        if (va[0] * vb[0] + va[1] * vb[1]) / (speed_a * speed_b) < MIN_COSINE:
            return None
        predicted, limit = (last[0] + va[0] * gap, last[1] + va[1] * gap), MAX_MISS
    else:
        predicted, limit = last, MAX_MISS_STILL
    error = math.dist(predicted, first) / size
    return error if error <= limit else None


def rejoin(observations, fps):
    """Join a track that ended to one that started shortly after. One-to-one, best fit first."""
    tracks = group_tracks(observations)
    candidates = []
    for a in tracks:
        for b in tracks:
            if a != b and (error := rejoin_error(tracks[a], tracks[b], fps)) is not None:
                candidates.append((error, a, b))
    successor, taken, joins = {}, set(), []
    for error, a, b in sorted(candidates):
        if a in successor or b in taken:
            continue
        successor[a] = b
        taken.add(b)
        end, start = max(tracks[a]), min(tracks[b])
        joins.append({"first": a, "second": b, "group": _group(tracks[a]), "gap_frames": start - end,
                      "error": error, "last": tracks[a][end], "next": tracks[b][start]})
    for head in [i for i in successor if i not in taken]:  # follow chains a -> b -> c
        piece = head
        while piece in successor:
            piece = successor[piece]
            for frame, o in tracks.pop(piece).items():
                tracks[head][frame] = {**o, "track_id": head}
    return flatten(tracks), joins
