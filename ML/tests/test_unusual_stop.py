"""unusual_stop: a hint for the operator, never an accident. Scenarios are simulated."""
import pytest
import yaml

from access_sim import LANES, THREE, drive, parked, queue, run, stream
from track import ROOT

EXPECTED = yaml.safe_load((ROOT / "tests" / "unusual_stop_cases.yaml").read_text(encoding="utf-8"))


def scenarios():
    """name -> (vehicles, seconds, signal, freeze from this time)."""
    sides = stream([LANES[0], LANES[2]], 6, 150)
    used = [drive(LANES[1], s) for s in range(0, 30, 6)]
    stop = drive(LANES[1], 30, stop_at=0.45)
    jam = [v for i, x in enumerate(LANES) for v in queue(x, offset=i * 1.0)]
    free_left = stream([LANES[0]], 6, 150) + [v for i, x in enumerate(LANES[1:]) for v in queue(x, offset=i * 1.0)]
    passing = [drive(LANES[1] + 0.1, s) for s in range(40, 150, 6)]  # same zone, beside the parked car
    # traffic that moves in the parked car's zone but turns off before the exit line
    turning = [lambda t, v=drive(LANES[1] + 0.1, s): v(t) if v(t) and v(t)[2] > 0.6 else None
               for s in range(10, 150, 8)]
    return {
        "parked_from_start_no_exits": (sides + [parked(LANES[1], 0.45)] + turning, 150, "unknown", None),
        "stops_after_traffic": (sides + used + [stop], 150, "unknown", None),
        "stops_then_drives_on": (sides + used + [drive(LANES[1], 30, stop_at=0.45, release=90)]
                                 + [drive(LANES[1], s) for s in range(96, 150, 6)], 150, "unknown", None),
        "stops_briefly": (sides + used + [drive(LANES[1], 30, stop_at=0.45, release=55)], 150, "unknown", None),
        "parked_from_start_unused": (sides + [parked(LANES[1], 0.45)], 150, "unknown", None),
        "parked_from_start_used_later": (sides + [parked(LANES[1], 0.45)] + passing, 150, "unknown", None),
        "stops_on_red": (sides + used + [stop], 150, "red", None),
        "queue_red": (jam, 150, "red", None),
        "queue_unknown_signal": (jam, 150, "unknown", None),
        "queue_in_stopped_zone_green": (sides + used + queue(LANES[1], offset=30, count=3, every=5), 150,
                                        "green", None),
        "free_left_beside_red": (free_left, 150, "unknown", None),
        "lone_stop_beside_queue_unknown": (stream([LANES[0]], 6, 150) + used + [stop]
                                           + queue(LANES[2], offset=1.0), 150, "unknown", None),
        "all_zones_blocked_green": (jam, 150, "green", None),
        "bad_camera": (sides + used + [stop], 130, "unknown", 55),
    }


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_hint_matches_what_was_written_first(name):
    vehicles, seconds, signal, freeze = scenarios()[name]
    results = run(THREE, vehicles, seconds, signal, freeze, "north")
    ever = sorted({zone for r in results for zone in r["unusual_stop"]})
    assert (results[-1]["unusual_stop"], ever) == (EXPECTED[name]["end"], EXPECTED[name]["ever"])


def test_every_scenario_has_an_expectation():
    assert set(scenarios()) == set(EXPECTED)
