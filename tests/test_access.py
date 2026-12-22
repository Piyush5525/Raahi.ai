"""System 2 tests. The scenarios are simulated."""
import itertools

import numpy as np
import pytest

from access_monitor import ACCESS, load
from access_rules import Stabiliser, ambulance_access, decide
from access_sim import NEW_EXPECTED, THREE, compare, new_cases, run, scenarios
from access_evidence import CameraHealth

LIMITS = load(ACCESS)["normal"]


@pytest.fixture(scope="module")
def table():
    return compare()


def test_every_scenario_matches_what_was_written_first(table):
    assert [name for name, _, _, passed in table if not passed] == []


def test_new_cases_match_what_was_written_first():
    assert [name for name, _, _, passed in compare(new_cases(), NEW_EXPECTED) if not passed] == []


def test_closed_is_never_reported(table):
    assert all(r["status"] != "closed" for _, _, results, _ in table for r in results)


def test_status_uses_only_the_past():
    layout, vehicles, _, signal, _, direction = scenarios()["one_zone_blocked"]
    short = run(layout, vehicles, 80, signal, None, direction)
    long = run(layout, vehicles, 110, signal, None, direction)
    assert long[:len(short)] == short


def zone(**changes):
    z = {"arrivals": 3, "exits": {}, "vehicles": 1, "stopped": 0, "longest_stop_s": 0.0,
         "occupancy": 0.5, "since_car_exit_s": None, "obstructed": False,
         "queued": False, "parked_only": False}
    return {**z, **changes}


def evidence(*zones, observed=100.0):
    return {"observed_s": observed, "tracking_poor": False, "short_track_share": 0.0,
            "zones": {f"z{i}": z for i, z in enumerate(zones)}}


@pytest.mark.parametrize("group", ["two_wheeler", "bicycle", "auto"])
def test_small_vehicle_exits_never_make_access_likely(group):
    e = evidence(zone(exits={group: 20}), zone(exits={group: 20}))
    status = decide(e, LIMITS)[0]
    assert status == "uncertain"
    for claimed in ("open", "partial", status):
        assert ambulance_access(claimed, e, LIMITS) == "unknown"


def test_closed_needs_known_green_healthy_camera_clear_view_and_enough_video():
    stuck = zone(obstructed=True, stopped=2, longest_stop_s=80.0)
    e = evidence(stuck, stuck)
    assert decide(e, LIMITS, "green")[0] == "suspected_closed"
    assert decide(e, LIMITS, "unknown")[0] == "uncertain"
    assert decide(e, LIMITS, "red")[0] == "uncertain"
    assert decide(e, LIMITS, "green", ["frozen"])[0] == "uncertain"
    assert decide(e, LIMITS, "green", view="limited")[0] == "uncertain"
    assert decide(evidence(stuck, stuck, observed=20.0), LIMITS, "green")[0] == "uncertain"


def test_flickering_evidence_does_not_flicker_the_status():
    stable = Stabiliser(10)
    seen = [stable.update(t, status, "r")[0]
            for t, status in zip(range(60), itertools.cycle(["open"] * 4 + ["partial"] * 4))]
    assert set(seen) == {"uncertain"}


def picture(seed=0):
    rng = np.random.default_rng(seed)
    coarse = rng.integers(60, 200, (45, 80), np.uint8)
    return np.repeat(np.repeat(coarse, 8, 0), 8, 1)[..., None].repeat(3, 2)


def faults_after(change):
    health = CameraHealth(load(ACCESS)["camera"])
    rng = np.random.default_rng(1)
    found = []
    for i in range(40):
        frame = picture() + rng.integers(0, 4, (360, 640, 3), np.uint8)
        found = health.update(i / 5, frame if i < 10 else change(frame))
    return found


def test_healthy_camera_has_no_fault():
    assert faults_after(lambda f: f) == []


@pytest.mark.parametrize("fault, change", [
    ("dark", lambda f: f // 8),
    ("blurred", lambda f: __import__("cv2").GaussianBlur(f, (31, 31), 10)),
    ("moved", lambda f: np.roll(f, 60, axis=1)),
    ("blocked", lambda f: np.concatenate([np.full_like(f[:, :480], 90), f[:, 480:]], axis=1)),
    ("frozen", lambda f: picture()),
])
def test_camera_faults_are_found(fault, change):
    assert fault in faults_after(change)


def test_three_zone_layout_is_used():
    assert list(THREE["directions"]["north"]["zones"]) == ["zone1", "zone2", "zone3"]
