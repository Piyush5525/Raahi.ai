"""System 4 tests on FICTIONAL roads and SIMULATED trips.

The limits below were written before the first run. Do not loosen them to make a test pass.
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import eta_match  # noqa: E402
import eta_sim  # noqa: E402
from eta_network import Edge, Network, build_links  # noqa: E402
from eta_times import Links, summarise, traversals  # noqa: E402

import pandas as pd  # noqa: E402


def line_world(n=10, step=100.0, highway="residential"):
    edges = [Edge(i, i + 1, LineString([(i * step, 0), ((i + 1) * step, 0)]), highway, "Main") for i in range(n)]
    return Network(edges)


def row(t, x, y=0.0, age=10.0, trip="a"):
    return {"t": t, "x": x, "y": y, "age_s": age, "trip_id": trip}


def test_trips_split_on_gap_jump_stale_and_trip_change():
    rows = [row(0, 0), row(30, 100), row(60, 200),
            row(400, 300), row(430, 400), row(460, 500),        # long gap before 400
            row(490, 5000),                                     # impossible jump
            row(520, 5100), row(550, 5200),
            row(580, 5300, trip="b"), row(610, 5400, trip="b"), row(640, 5500, trip="b"),
            row(670, 5600, age=600, trip="b")]                  # stale
    trips, why = eta_match.split_trips(rows)
    assert [len(t) for t in trips] == [3, 3, 3, 3]
    assert why["stale fix dropped"] == 1 and why["split: long gap"] == 1 and why["split: impossible jump"] == 1


def test_one_way_street_is_never_driven_backwards():
    runs, reasons = eta_match.match(line_world(), [(0, 800, 3), (30, 500, 3), (60, 200, 3)])
    assert not runs and all(reasons)


def test_links_cover_every_segment_once_and_stay_in_size():
    net = eta_sim.world()
    links = build_links(net)
    used = [i for link in links for i in link]
    assert sorted(used) == list(range(len(net.edges)))
    for link in build_links(line_world(30)):
        assert 300 <= 100 * len(link) <= 500
    for link in links:
        assert len({net.edges[i].level for i in link}) == 1          # a flyover is never joined to the ground
        assert len({net.edges[i].name for i in link}) == 1


def test_travel_time_and_stop_time():
    net = line_world(12)
    links = Links(net, build_links(net), stops=[("s1", 600.0, 8.0), ("other side", 600.0, -8.0)])
    assert sum(len(v) for v in links.stops.values()) == 1            # only the stop on the left
    first = links.of_edge[5][0]
    # 10 m/s, with 40 s standing at the stop at 600 m
    run = {"path": list(range(12)), "s": np.array([0, 300, 600, 600, 900, 1200.0]),
           "times": [0, 30, 60, 100, 130, 160]}
    done = {x["link"]: x for x in traversals(net, links, run, None)}
    x = done[first]
    assert x["stop_time_flagged"] and x["seconds"] - x["seconds_without_stop"] == pytest.approx(40, abs=1)
    assert links.length[first] / x["seconds_without_stop"] == pytest.approx(10, rel=0.05)
    assert all(not v["stop_time_flagged"] for k, v in done.items() if k != first)
    for x in traversals(net, links, run, {"not this stop"}):          # the route does not serve it
        assert not x["stop_time_flagged"]


def test_stop_beside_signal_is_marked():
    net = line_world(12)
    links = Links(net, build_links(net), stops=[("s1", 600.0, 8.0)], signals=[(620.0, 0.0)])
    assert all(signal for entries in links.stops.values() for _, _, signal in entries)


def test_low_data_below_five_buses():
    net = line_world(12)
    links = Links(net, build_links(net))
    one = {"link": 0, "t_in": 100.0, "t_out": 140.0, "seconds": 40.0, "seconds_without_stop": 40.0,
           "stop_time_flagged": False, "stop_beside_signal": False, "feed_delay_s": 30.0}
    few = pd.DataFrame([{**one, "bus": b} for b in "abcd"] + [{**one, "bus": "a"}])
    assert bool(summarise(few, links).low_data.iloc[0])
    enough = pd.DataFrame([{**one, "bus": b} for b in "abcde"])
    out = summarise(enough, links).iloc[0]
    assert not out.low_data and out.buses == 5 and out.bus_speed_kmh == pytest.approx(links.length[0] / 40 * 3.6)


# ---- simulated trips -------------------------------------------------------

def test_random_routes_accuracy():
    got = eta_sim.figures(eta_sim.run("random routes", 100))
    assert got["matched path that is right"] >= 0.97
    assert got["steps matched"] >= 0.50
    assert got["link speed error, median"] <= 0.20


@pytest.mark.parametrize("scenario", ["flyover", "road below"])
def test_never_guesses_between_flyover_and_road_below(scenario):
    total = eta_sim.run(scenario, 60)
    assert total["wrong_level"] == 0


def test_parallel_roads_are_not_guessed():
    total = eta_sim.run("parallel roads", 60)
    assert total["claimed_m"] == 0 or total["right_m"] / total["claimed_m"] >= 0.95


def test_u_turn():
    got = eta_sim.figures(eta_sim.run("U-turn", 60))
    assert got["matched path that is right"] >= 0.95
    assert got["true path recovered"] >= 0.30


# ---- short links and standing buses (expected results written before the code) ------------------------------

def one_link(step, n):
    net = line_world(n, step)
    return net, Links(net, build_links(net))


def test_link_under_50_m_is_never_timed():
    for length, expected in ((40.0, 0), (60.0, 1)):
        net, links = one_link(length, 1)
        run = {"path": [0], "s": np.array([0.0, length]), "times": [0, 30], "xy": [(-10, 0), (length + 60, 0)]}
        assert len(traversals(net, links, run, None)) == expected


def test_standing_bus_with_gps_jitter_is_not_timed():
    net, links = one_link(60.0, 1)
    jitter = [(10, 5), (35, -8), (20, 12), (45, 0)]                     # all within 50 m of each other
    run = {"path": [0], "s": np.array([0.0, 30, 30, 60]), "times": [0, 30, 60, 90], "xy": jitter}
    assert traversals(net, links, run, None) == []


def test_bus_that_waited_and_then_drove_on_is_still_timed():
    net, links = one_link(100.0, 1)
    run = {"path": [0], "s": np.array([0.0, 50, 52, 100]), "times": [0, 30, 60, 90],
           "xy": [(-20, 0), (50, 0), (52, 0), (130, 0)]}
    assert len(traversals(net, links, run, None)) == 1
