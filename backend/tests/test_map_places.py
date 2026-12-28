"""Names of places on the local map: only what OpenStreetMap names, at the place where it is mapped."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from v1 import roads  # noqa: E402

OSM = """<osm><node id="1" lat="28.45" lon="77.05"><tag k="name" v="Test Chowk"/></node>
<node id="2" lat="28.4501" lon="77.0501"><tag k="name" v="Test Chowk"/><tag k="junction" v="yes"/></node>
<node id="3" lat="28.46" lon="77.06"><tag k="name" v="Exit 3"/><tag k="highway" v="motorway_junction"/></node>
<node id="4" lat="29.9" lon="77.06"><tag k="name" v="Far Chowk"/></node>
<node id="5" lat="28.47" lon="77.06"><tag k="name" v="A Shop"/><tag k="shop" v="yes"/></node></osm>"""


@pytest.mark.parametrize("name, tags, kind", [
    ("Sikanderpur Metro Station", {}, "station"), ("Atlas Chowk", {}, "junction"), ("Wazirabad", {"place": "village"}, "village"),
    ("Atlas Chowk", {"public_transport": "platform"}, "stop"), ("Exit 9", {"highway": "motorway_junction"}, None), ("Gate 2", {"barrier": "gate"}, None), ("", {}, None)])
def test_what_counts_as_a_place(name, tags, kind):
    assert roads.place_kind(name, tags) == kind


def test_only_named_places_inside_the_district_and_each_once(tmp_path, monkeypatch):
    monkeypatch.setattr(roads, "DATA", tmp_path)
    ring = [[77.0, 28.4], [77.1, 28.4], [77.1, 28.5], [77.0, 28.5], [77.0, 28.4]]
    (tmp_path / "boundary.geojson").write_text(json.dumps({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}}), encoding="utf-8")
    (tmp_path / "roads.osm").write_text(OSM, encoding="utf-8")
    assert [(r["properties"]["name"], r["geometry"]["coordinates"]) for r in roads.places()] == [("Test Chowk", (77.05, 28.45))]
    assert len(json.loads((tmp_path / "map_places.geojson").read_text(encoding="utf-8"))["features"]) == 1
