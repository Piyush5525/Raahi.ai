"""Smarter rerouting: a far jam counts less, and weak data needs a bigger saving. FICTIONAL map.

Expected results written before the code. The road A-B is 3000 m, B-C 500 m; every road is 36 km/h (10 m/s).
"""
import math
import random
import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from eta_network import Edge, Network  # noqa: E402
from route_engine import CFG, Engine, Router, Speed, lasting, needed  # noqa: E402

RULES = {"min_saving_s": 60, "persist_s": 600, "near_s": 60, "far_weight": 1.0, "age_weight": 0.5,
         "weak_weight": 1.0, "near_factor": 0.75, "floor_s": 45}
OFF = {"min_saving_s": 60}
NORMAL = Speed(36, 36, 36, "b usual bus")
JAM = Speed(7.2, 7.2, 7.2, "SIMULATED traffic", 0)  # 20 % of normal: 500 m takes 250 s in place of 50 s


def test_a_jam_within_a_minute_counts_in_full_and_a_far_one_counts_less():
    assert lasting(RULES, 30) == 1.0
    assert lasting(RULES, 60) == 1.0
    assert lasting(RULES, 660) == pytest.approx(math.exp(-1))
    assert lasting(RULES, 1260) < lasting(RULES, 660)
    assert lasting(OFF, 5000) == 1.0


def test_near_and_confirmed_needs_a_smaller_saving_but_never_under_the_floor():
    assert needed(RULES, (30, 0, False)) == 45
    assert needed({**RULES, "near_factor": 0.5}, (30, 0, False)) == 45


def test_far_old_and_weak_data_need_a_bigger_saving():
    far = needed(RULES, (660, 0, False))
    assert far == pytest.approx(60 * (1 + (1 - math.exp(-1))))
    assert needed(RULES, (660, 900, False)) == pytest.approx(far + 30)
    assert needed(RULES, (660, 0, True)) == pytest.approx(far + 60)
    assert needed(RULES, (30, 0, True)) == pytest.approx(120)  # near but weak is not "near and confirmed"


def test_with_the_new_settings_off_the_needed_saving_is_the_old_one():
    for problem in (None, (30, 0, False), (900, 900, True)):
        assert needed(OFF, problem) == 60


def engine(rules):
    edges = [Edge("A", "B", LineString([(0, 0), (3000, 0)]), "primary", "Long Road"),
             Edge("B", "C", LineString([(3000, 0), (3500, 0)]), "primary", "Jam Road")]
    router = Router(Network(edges), [NORMAL, NORMAL])
    cfg = {**CFG, "reroute": {**CFG["reroute"], **rules}}
    found = Engine(router, cfg=cfg)
    found.normal = [NORMAL, NORMAL]
    router.speeds = [NORMAL, JAM]
    found.live, found.slow = {1}, {1}
    return found


def test_the_time_of_a_far_jam_is_weighed_by_the_chance_it_is_still_there():
    now = engine({"persist_s": 600, "near_s": 60})
    with now.looking(origin="A"):
        eta = now.time_of([0, 1], 0.0, {})[0]
    p = math.exp(-(300 - 60) / 600)  # the jam is 300 s of driving away
    assert eta == pytest.approx(300 + p * 250 + (1 - p) * 50)


def test_without_the_setting_the_jam_counts_in_full():
    old = engine({"persist_s": 0})
    with old.looking(origin="A"):
        assert old.time_of([0, 1], 0.0, {})[0] == pytest.approx(550)


def test_a_closed_road_is_never_weighed():
    now = engine({"persist_s": 600, "near_s": 60})
    with now.looking(origin="A"):
        assert 1 not in now.costs({1: ("closed", None, "")})


def test_the_quick_costs_are_always_the_costs_worked_out_road_by_road():
    """The engine keeps the seconds of every road between two routes. They must never be old ones."""
    rnd, now = random.Random(3), engine({"persist_s": 600, "near_s": 60})
    speeds = [NORMAL, JAM, Speed(20, 15, 30, "a recent bus", 60)]
    for turn in range(300):
        if turn % 3 == 0:
            now.router.speeds = [rnd.choice(speeds), rnd.choice(speeds)]  # a new list, as every bus refresh gives
        elif turn % 3 == 1:
            now.router.speeds[rnd.randrange(2)] = rnd.choice(speeds)  # and changed in place
        now.normal = [rnd.choice(speeds[::2]), NORMAL]
        now.live = {i for i in (0, 1) if rnd.random() < 0.5}
        state = {i: (rnd.choice(["closed", "partial", "clear"]), None, "") for i in (0, 1) if rnd.random() < 0.4}
        with now.looking(origin="A"):
            assert now.reach[1] == pytest.approx(3000 / (now.normal[0].kmh / 3.6))
            slow = {i: now.edge_seconds(i, now.factor(i, state.get(i, ("clear",))[0])) for i in (0, 1)
                    if state.get(i, ("clear",))[0] != "closed"}
            assert now.costs(state) == slow
        assert now.costs({}) == {i: now.edge_seconds(i) for i in (0, 1)}
