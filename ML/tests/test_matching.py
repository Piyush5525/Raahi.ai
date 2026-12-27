import pytest

from matching import iou, match


def pred(box, group="car", conf=0.9):
    return {"box": box, "group": group, "conf": conf}


def truth(box, group="car"):
    return {"box": box, "group": group}


def test_iou_values():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert iou([0, 0, 10, 10], [10, 0, 20, 10]) == 0.0  # touching edges
    assert iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)


def test_threshold_is_inclusive():
    assert match([pred([0, 0, 10, 10])], [truth([0, 0, 10, 5])], 0.5) == [(0, 0)]
    assert match([pred([0, 0, 10, 10])], [truth([0, 0, 10, 4.9])], 0.5) == []


def test_one_truth_is_matched_only_once():
    preds = [pred([0, 0, 10, 10], conf=0.5), pred([0, 0, 10, 10], conf=0.8)]
    assert match(preds, [truth([0, 0, 10, 10])]) == [(1, 0)]


def test_picks_the_best_overlapping_truth():
    truths = [truth([0, 0, 10, 7]), truth([0, 0, 10, 10])]
    assert match([pred([0, 0, 10, 10])], truths) == [(0, 1)]


def test_group_must_match_unless_disabled():
    preds, truths = [pred([0, 0, 10, 10], "bus")], [truth([0, 0, 10, 10], "truck")]
    assert match(preds, truths) == []
    assert match(preds, truths, same_group=False) == [(0, 0)]


def test_empty_inputs():
    assert match([], [truth([0, 0, 1, 1])]) == []
    assert match([pred([0, 0, 1, 1])], []) == []
