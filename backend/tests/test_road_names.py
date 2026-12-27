"""A map entry can carry two spellings of one road name. The driver must never see them as a code list."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import system4  # noqa: E402
from eta_network import build_links, from_graphml  # noqa: E402
from route_map import PilotMap, one_name  # noqa: E402


@pytest.mark.parametrize("raw, shown", [
    ("['Doctor A.P.J. Abdul Kalam Marg', 'Doctor Avul Pakir Jainulabdeen Abdul Kalam Marg']", "Doctor A.P.J. Abdul Kalam Marg"),
    ('["Saint Mary\'s Road", "Other"]', "Saint Mary's Road"),
    ("Aurobindo Marg", "Aurobindo Marg"),
    ("", ""),
])
def test_one_name(raw, shown):
    assert one_name(raw) == shown


def test_no_road_on_the_app_map_is_named_as_a_list():
    assert [e.name for e in PilotMap().network.edges if e.name.startswith("[")] == []


def test_renaming_for_display_leaves_bus_speeds_on_the_same_roads():
    """Recorded speeds are filed by link number, and links are cut where the road name changes. So the app must cut
    them from the names as the map file has them, exactly as system4.py did when it filed the speeds."""
    pilot = PilotMap()
    assert pilot.links == build_links(from_graphml(system4.MAP, pilot.project))
