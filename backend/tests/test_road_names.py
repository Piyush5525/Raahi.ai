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


def test_line_ends_stay_the_same_so_the_bus_speed_tables_are_not_refused():
    """Git for Windows once rewrote them, and the app said that its tables were "from older code"."""
    root = Path(__file__).resolve().parents[2]
    made_by = [root / "backend/config/eta.yaml", root / "backend/src/system4.py", *(root / "backend/src").glob("eta_*.py")]
    assert len(made_by) > 4 and not [p.name for p in made_by if b"\r\n" in p.read_bytes()]
    assert "* text=auto eol=lf" in (root / ".gitattributes").read_text(encoding="utf-8").splitlines()
