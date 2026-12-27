"""Roundabout instructions. A FICTIONAL ring driven clockwise (India drives on the left). Expected written first."""
import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from eta_network import Edge, Network  # noqa: E402
from route_engine import Engine, Router, Speed  # noqa: E402

XY = {"s": (0, -20), "w": (-20, 0), "n": (0, 20), "e": (20, 0), "A": (0, -200), "W": (-200, 0), "N": (0, 200),
      "E": (200, 0)}
ROADS = [("A", "s", "South Road"), ("w", "W", "West Road"), ("n", "N", "North Road"), ("e", "E", "East Road")]
RING = [("s", "w"), ("w", "n"), ("n", "e"), ("e", "s")]


def engine(ring=RING):
    edges = [Edge(u, v, LineString([XY[u], XY[v]]), "primary", name) for u, v, name in ROADS]
    edges += [Edge(u, v, LineString([XY[u], XY[v]]), "primary", "Rotary 14") for u, v in ring]
    made = Engine(Router(Network(edges), [Speed(36, 36, 36, "d assumption")] * len(edges)), radius_m=1000)
    made.roundabouts = {i for i in range(len(ROADS), len(edges))}
    return made


def path(made, *nodes):
    return [next(i for i, e in enumerate(made.router.net.edges) if (e.u, e.v) == (u, v))
            for u, v in zip(nodes, nodes[1:])]


@pytest.mark.parametrize("nodes, action, road", [
    (("A", "s", "w", "W"), "roundabout:left:1", "West Road"),
    (("A", "s", "w", "n", "N"), "roundabout:straight:2", "North Road"),
    (("A", "s", "w", "n", "e", "E"), "roundabout:right:3", "East Road")])
def test_one_instruction_for_the_whole_roundabout(nodes, action, road):
    made = engine()
    assert made.turn_list(path(made, *nodes)) == [(180, action, road)]


def test_the_exit_number_is_left_out_when_the_ring_is_not_whole():
    made = engine(RING[:3])  # part of the ring is missing from the map, so exits cannot be counted safely
    assert made.turn_list(path(made, "A", "s", "w", "n", "N")) == [(180, "roundabout:straight:", "North Road")]


def test_already_on_the_roundabout_says_only_where_to_leave_it():
    made = engine()
    ((_, action, road),) = made.turn_list(path(made, "s", "w", "n", "N"))
    assert action.startswith("roundabout:") and action.endswith(":") and road == "North Road"
