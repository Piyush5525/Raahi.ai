"""How long slowdowns last. FICTIONAL bus timings. Expected results written before the code.

One window every 5 minutes, each looking back 15. A link is slow below 0.6 of its own usual (median) speed.
"""
import pandas as pd

from slowdowns import episodes, summary, windows

STEP = 300


def series(speeds, link=0, start=0):
    """{(link, step): km/h} with None meaning too few buses."""
    return {(link, start + n * STEP): kmh for n, kmh in enumerate(speeds) if kmh is not None}


def test_a_window_needs_five_different_buses():
    rows = pd.DataFrame([{"link": 0, "bus": f"b{n}", "t_out": 100 + n, "kmh": 20 + n} for n in range(5)])
    assert windows(rows)[(0, 300)] == 22
    assert windows(rows.iloc[:4]) == {}
    assert windows(rows.assign(bus="one bus")) == {}


def test_a_window_looks_back_fifteen_minutes_and_no_further():
    rows = pd.DataFrame([{"link": 0, "bus": f"b{n}", "t_out": 100, "kmh": 20} for n in range(5)])
    assert sorted(t for _, t in windows(rows)) == [300, 600, 900]


def test_a_slowdown_seen_starting_and_ending_is_counted_with_its_length():
    found = episodes(series([20] * 12 + [8, 8, 8] + [20] * 3))
    assert [(e["minutes"], e["complete"]) for e in found] == [(15, True)]


def test_a_slowdown_cut_off_by_missing_data_does_not_count_as_complete():
    found = episodes(series([20] * 12 + [8, 8, None] + [20] * 3))
    assert [(e["minutes"], e["complete"]) for e in found] == [(10, False)]


def test_a_link_seen_for_less_than_an_hour_has_no_usual_speed():
    assert episodes(series([20] * 6 + [8] + [20] * 4)) == []


def test_too_little_data_is_said_so_with_what_more_is_needed():
    found = episodes(series([20] * 12 + [8, 8] + [20] * 3))
    out = summary(found, days=1)
    assert out["complete"] == 1 and not out["enough"] and out["median_minutes"] == 10
    assert out["more_days_needed"] == 99  # 100 wanted, one a day


def test_enough_needs_a_hundred_slowdowns_and_three_days():
    many = [{"minutes": 10, "complete": True}] * 120
    assert summary(many, days=3)["enough"] and summary(many, days=3)["more_days_needed"] == 0
    assert not summary(many, days=1)["enough"] and summary(many, days=1)["more_days_needed"] == 2


def test_no_slowdowns_at_all():
    out = summary([], days=1)
    assert out["complete"] == 0 and out["median_minutes"] is None and out["more_days_needed"] is None
