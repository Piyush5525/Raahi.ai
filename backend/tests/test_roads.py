"""Road map checks on a tiny HAND-MADE map: no download."""
import sys
from pathlib import Path

import networkx as nx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from roads import level_crossings, missing  # noqa: E402


def toy():
    """A flyover going east crosses a road going north, with no junction between them."""
    graph = nx.MultiDiGraph(crs="epsg:4326")
    for node, x, y in ((1, 77.00, 28.50), (2, 77.02, 28.50), (3, 77.01, 28.49), (4, 77.01, 28.51)):
        graph.add_node(node, x=x, y=y)
    graph.add_edge(1, 2, osmid=10, length=300.0, bridge="yes")
    graph.add_edge(3, 4, osmid=20, length=100.0)
    return graph


def test_a_flyover_crosses_without_joining():
    graph = toy()
    assert level_crossings(graph) == 1
    assert not nx.has_path(graph, 1, 4)  # no turning from the flyover onto the road below


def test_missing_tags_are_counted_from_the_mapped_tags():
    ways, gaps = missing(toy(), {10: {"lanes": "2", "oneway": "yes"}, 20: {}})
    assert ways == 2
    assert gaps["maxspeed"] == (1.0, 1.0)
    assert gaps["lanes"] == gaps["oneway"] == pytest.approx((0.5, 0.25))
