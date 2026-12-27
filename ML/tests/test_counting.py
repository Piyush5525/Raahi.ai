import pytest
import torch

from group_nms import keep_indices
from tracking_logic import LineCounter, bottom_centre, majority_group

LABELS = {"down": "towards", "up": "away"}


def line():
    return LineCounter((0, 100), (200, 100), margin=5)  # horizontal line at y = 100


def feed(counter, track_id, ys, x=50):
    return [counter.update(track_id, (x, y)) for y in ys]


def test_crossing_is_counted_on_the_crossing_frame():
    assert feed(line(), 1, [80, 90, 110, 120]) == [None, None, 1, None]


def test_direction_names():
    counter = line()
    down = feed(counter, 1, [80, 120])[-1]
    up = feed(counter, 2, [120, 80])[-1]
    assert counter.direction_name(down, LABELS) == "towards"
    assert counter.direction_name(up, LABELS) == "away"


def test_direction_does_not_depend_on_point_order():
    counter = LineCounter((200, 100), (0, 100), margin=5)
    assert counter.direction_name(feed(counter, 1, [80, 120])[-1], LABELS) == "towards"


def test_vertical_line_uses_left_and_right():
    counter = LineCounter((100, 0), (100, 200), margin=5)
    counter.update(1, (80, 50))
    side = counter.update(1, (130, 50))
    assert counter.direction_name(side, {"right": "east", "left": "west"}) == "east"


def test_each_track_counts_only_once():
    results = feed(line(), 1, [80, 120, 80, 120, 80])
    assert [r for r in results if r is not None] == [1]


def test_two_tracks_count_separately():
    counter = line()
    assert feed(counter, 1, [80, 120])[-1] == 1
    assert feed(counter, 2, [80, 120])[-1] == 1


def test_jitter_on_the_line_is_ignored():
    assert set(feed(line(), 1, [96, 104, 97, 103, 100, 105, 95])) == {None}


def test_slow_crossing_through_the_dead_band_counts():
    assert feed(line(), 1, [90, 97, 100, 103, 110])[-1] == 1


def test_track_starting_on_the_line_is_not_counted():
    assert set(feed(line(), 1, [100, 120, 130])) == {None}


def test_passing_beyond_the_end_of_the_line_is_not_counted():
    assert set(feed(line(), 1, [80, 120], x=250)) == {None}


def test_zero_length_line_is_rejected():
    with pytest.raises(ValueError):
        LineCounter((1, 1), (1, 1), margin=1)


def test_bottom_centre():
    assert bottom_centre([10, 20, 30, 60]) == (20, 60)


def test_majority_vote_beats_flicker():
    seen = [("car", 0.9), ("van", 0.95), ("car", 0.4), ("car", 0.3), ("van", 0.9)]
    assert majority_group(seen) == "car"


def test_majority_vote_tie_uses_confidence():
    assert majority_group([("truck", 0.3), ("bus", 0.8)]) == "bus"


def test_group_nms_removes_only_same_group_duplicates():
    boxes = torch.tensor([[0, 0, 100, 100]] * 3, dtype=torch.float32)
    scores = torch.tensor([0.5, 0.9, 0.4])
    # Truck and LCV are one group, so one survives; the car box is another group.
    assert sorted(keep_indices(boxes, scores, ["Truck", "LCV", "Sedan"]).tolist()) == [1, 2]


def test_group_nms_keeps_separate_vehicles_and_handles_empty():
    boxes = torch.tensor([[0, 0, 10, 10], [50, 50, 60, 60]], dtype=torch.float32)
    assert len(keep_indices(boxes, torch.tensor([0.9, 0.8]), ["SUV", "SUV"])) == 2
    assert len(keep_indices(torch.empty(0, 4), torch.empty(0), [])) == 0
