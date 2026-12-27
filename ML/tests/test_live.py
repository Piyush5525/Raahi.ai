"""Live mode must depend only on the current and past frames."""
import random

from tracking_logic import LiveCounter, live_crossings

LABELS = {"down": "towards", "up": "away"}


def counter():
    return LiveCounter((0, 500), (1000, 500), 10, LABELS)


def obs(frame, y, track_id=1, group="car", x=100):
    return {"frame": frame, "track_id": track_id, "group": group, "conf": 0.8,
            "box": [x, y - 80, x + 100, y]}


def noisy_stream(seed=1, frames=80):
    """Several vehicles, both directions, with jitter, group flicker and gaps."""
    rng = random.Random(seed)
    stream = []
    for f in range(frames):
        seen = []
        for track_id in range(1, 7):
            start, speed = 200 + 90 * track_id, (9 if track_id % 2 else -9)
            if rng.random() < 0.85:
                seen.append(obs(f, start + speed * (f - 20) + rng.randint(-25, 25), track_id,
                                rng.choice(["car", "car", "truck"]), x=100 * track_id))
        stream.append(seen)
    return stream


def test_cutting_the_video_short_never_changes_earlier_crossings():
    stream = noisy_stream()
    full = list(live_crossings(stream, counter()))
    assert len(full) >= 3  # the test would be empty otherwise
    for end in range(len(stream) + 1):
        assert list(live_crossings(stream[:end], counter())) == [c for c in full if c["frame"] < end]


def test_changing_the_future_does_not_change_the_past():
    stream, other = noisy_stream(1), noisy_stream(2)
    for split in (25, 40, 55):
        mixed = stream[:split] + other[split:]
        early = [c for c in live_crossings(mixed, counter()) if c["frame"] < split]
        assert early == [c for c in live_crossings(stream, counter()) if c["frame"] < split]


def test_crossing_is_reported_before_the_next_frame_is_read():
    read = []

    def frames():
        for f, y in enumerate([400, 450, 540, 560, 580, 600]):
            read.append(f)
            yield [obs(f, y)]

    crossing = next(live_crossings(frames(), counter()))
    assert read[-1] == crossing["frame"]


def test_group_is_the_majority_at_the_moment_of_crossing():
    ys = [400, 420, 440, 540, 560, 580, 600, 620, 640]
    groups = ["car"] * 5 + ["truck"] * 4 + []
    stream = [[obs(f, y, group=g)] for f, (y, g) in enumerate(zip(ys, groups))]
    later = [[obs(f, 700, group="truck")] for f in range(9, 30)]  # truck wins eventually
    assert [c["group"] for c in live_crossings(stream + later, counter())] == ["car"]


def test_smoothing_ignores_one_jumping_box():
    stream = [[obs(f, y)] for f, y in enumerate([400, 410, 600, 420, 430])]
    assert list(live_crossings(stream, counter())) == []


def test_counts_once_and_ignores_jitter_in_the_dead_zone():
    wobble = [[obs(f, y)] for f, y in enumerate([495, 505] * 10)]
    assert list(live_crossings(wobble, counter())) == []
    back_and_forth = [[obs(f, y)] for f, y in enumerate([400] * 3 + [600] * 3 + [400] * 3 + [600] * 3)]
    assert [c["direction"] for c in live_crossings(back_and_forth, counter())] == ["towards"]


def test_late_track_and_short_track_need_no_future():
    # Three frames is enough: live mode has no minimum length or start/end rule.
    stream = [[obs(0, 450)], [obs(1, 560)], [obs(2, 580)]]
    assert [c["frame"] for c in live_crossings(stream, counter())] == [2]
