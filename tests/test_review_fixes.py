import pytest

from compare_counts import compare, expected_keys, load_manual
from count import count_rows
from track_fixes import merge_cross_group, rejoin
from tracking_logic import smooth


def obs(track_id, group, frames, box_at, conf=0.8):
    return [{"frame": f, "track_id": track_id, "group": group, "conf": conf, "box": box_at(f)} for f in frames]


def still(f):
    return [100, 100, 300, 250]


def moving(f):  # 10 px per frame to the right
    return [10 * f, 100, 10 * f + 100, 200]


# ---------------------------------------------------------- fix 1: one vehicle, two groups
def test_double_track_merges_into_the_more_confident_group():
    merged, merges = merge_cross_group(obs(1, "car", range(20), still, 0.9) + obs(2, "truck", range(25), still, 0.4))
    assert len(merges) == 1
    assert {(o["track_id"], o["group"]) for o in merged} == {(1, "car")}
    assert sorted(o["frame"] for o in merged) == list(range(25))  # extra frames are kept, none doubled


@pytest.mark.parametrize("small", ["two_wheeler", "bicycle"])
def test_small_vehicle_is_never_merged_into_a_larger_one(small):
    observations = obs(1, small, range(20), still, 0.3) + obs(2, "car", range(20), still, 0.9)
    assert merge_cross_group(observations)[1] == []


def test_brief_or_partial_overlap_does_not_merge():
    brief = obs(1, "car", range(20), still) + obs(2, "truck", range(15, 40), still)
    assert merge_cross_group(brief)[1] == []
    apart = obs(1, "car", range(20), still) + obs(2, "truck", range(20), lambda f: [200, 100, 400, 250])
    assert merge_cross_group(apart)[1] == []


# ---------------------------------------------------------------- fix 2: false crossings
CONFIG = {"line": [[0.0, 0.5], [1.0, 0.5]], "direction": {"down": "towards", "up": "away"}}


def rows(bottoms, track_id=1):
    return [{"frame": f, "time_s": f / 25, "track_id": track_id, "group": "car",
             "x1": 100, "y1": y - 80, "x2": 200, "y2": y} for f, y in enumerate(bottoms)]


def counted(bottoms):
    return [c["direction"] for c in count_rows(rows(bottoms), CONFIG, 1000, 1000, 25)]


def test_smoothing_removes_a_single_jump():
    points = [(0, y) for y in (10, 11, 90, 12, 13)]
    assert smooth(points)[2] == (0, 12)


def test_real_crossing_is_counted():
    assert counted(range(400, 700, 10)) == ["towards"]


def test_box_edge_jump_against_the_movement_is_ignored():
    # Drives towards the camera, then the bottom edge is hidden and jumps back up over the line.
    assert counted([520 + 5 * i for i in range(20)] + [440] * 8 + [640 + 5 * i for i in range(20)]) == []


def test_wobble_back_over_the_line_still_counts_once():
    bottoms = [450] * 8 + [540] * 8 + [450] * 8 + [540 + 5 * i for i in range(20)]
    assert counted(bottoms) == ["towards"]


def test_track_that_ends_where_it_started_is_not_counted():
    assert counted([450] * 10 + [560] * 10 + [450] * 10) == []


def test_short_track_is_not_counted():
    assert counted(range(400, 640, 30)) == []  # 8 frames = 0.32 s


def test_jitter_around_the_line_is_not_counted():
    assert counted([485, 515] * 15) == []


# ------------------------------------------------------------------- fix 3: broken tracks
def test_pieces_of_one_moving_vehicle_are_rejoined():
    joined, joins = rejoin(obs(1, "car", range(10), moving) + obs(2, "car", range(15, 25), moving), fps=25)
    assert [(j["first"], j["second"], j["gap_frames"]) for j in joins] == [(1, 2, 6)]
    assert {o["track_id"] for o in joined} == {1}


def test_chain_of_three_pieces_becomes_one_track():
    pieces = obs(1, "car", range(10), moving) + obs(2, "car", range(13, 23), moving) + obs(3, "car", range(26, 36), moving)
    assert {o["track_id"] for o in rejoin(pieces, fps=25)[0]} == {1}


@pytest.mark.parametrize("second", [
    obs(2, "truck", range(15, 25), moving),                                    # other group
    obs(2, "car", range(50, 60), moving),                                      # gap over 1 s
    obs(2, "car", range(15, 25), lambda f: [10 * f, 400, 10 * f + 100, 500]),  # wrong place
    obs(2, "car", range(15, 25), lambda f: [300 - 10 * f, 100, 400 - 10 * f, 200]),  # other direction
    obs(2, "car", range(5, 25), moving),                                       # overlaps in time
])
def test_rejoin_is_refused_when_anything_disagrees(second):
    assert rejoin(obs(1, "car", range(10), moving) + second, fps=25)[1] == []


# ----------------------------------------------------------------------- comparing counts
CLIPS = {"a.mp4": {"direction": {"down": "towards"}}}


def sheet(path, value):
    lines = ["clip,group,direction,manual_count"]
    lines += [f"{c},{g},{d},{value(g)}" for c, g, d in expected_keys(CLIPS)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_blank_cells_stop_with_a_clear_message(tmp_path):
    with pytest.raises(ValueError, match="8 of 8 cells .* are blank"):
        load_manual(sheet(tmp_path / "m.csv", lambda g: ""), CLIPS)


def test_non_numbers_are_refused(tmp_path):
    with pytest.raises(ValueError, match="whole number"):
        load_manual(sheet(tmp_path / "m.csv", lambda g: "two"), CLIPS)


def test_differences_are_reported(tmp_path):
    manual = load_manual(sheet(tmp_path / "m.csv", lambda g: 2 if g == "car" else 0), CLIPS)
    crossings = [{"clip": "a.mp4", "group": "car", "direction": "towards"}]
    assert compare(manual, crossings) == [("a.mp4", "car", "towards", 2, 1, -1)]
