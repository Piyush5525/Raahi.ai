"""Comparing bus speed windows. FICTIONAL timings. Expected results written before the code."""
import pandas as pd
import pytest

from bus_windows import choose, coverage, error


def test_coverage_is_the_share_of_road_length_with_a_speed_averaged_over_the_times():
    speeds = {(0, 300): 20.0, (0, 600): 20.0, (1, 600): 10.0}
    assert coverage(speeds, {0: 100.0, 1: 300.0}, [300, 600]) == pytest.approx((0.25 + 1.0) / 2)


def test_error_compares_a_window_with_what_the_next_buses_did():
    speeds = {(0, 300): 20.0}
    later = pd.DataFrame([{"link": 0, "bus": b, "t_out": t, "kmh": k} for b, t, k in
                          (("a", 400, 25), ("b", 500, 25), ("c", 700, 99))])
    assert error(speeds, later) == (pytest.approx(0.2), 1)   # 20 against 25 is 20 % off
    assert error(speeds, later.iloc[:1]) == (None, 0)        # one bus is not enough to compare with


def test_the_longest_window_that_predicts_no_more_than_a_point_worse_is_chosen():
    assert choose({15: 0.20, 20: 0.205, 30: 0.24}) == 20
    assert choose({15: 0.20, 20: 0.23, 30: 0.205}) == 30
    assert choose({15: 0.20, 20: 0.30, 30: 0.30}) == 15
