"""Our own detailed map: what is taken from OpenStreetMap, what is left out, and how the tiles are served."""
import gzip
import sqlite3

import pytest

import api_run
from v1 import land


def test_a_height_is_only_what_openstreetmap_says():
    assert land.height({"height": "21"}) == 21 and land.height({"height": "21 m"}) == 21
    assert land.height({"building:levels": "4"}) is not None  # floors are known, and said to be known
    for nothing in ({}, {"height": "tall"}, {"height": ""}, {"building:levels": "many"}):
        assert land.height(nothing) is None


def test_without_the_file_the_map_says_so(tmp_path):
    none = land.Tiles(tmp_path / "nothing.tiles")
    assert none.about()["ready"] is False and none.tile(12, 2930, 1700) is None


@pytest.fixture(scope="module")
def tiles():
    found = land.Tiles()
    if not found.about()["ready"]:
        pytest.skip("the detailed map was not made on this computer (dev.ps1 land)")
    return found


def test_the_tiles_cover_gurugram_and_nothing_else(tiles):
    about = tiles.about()
    assert about["ready"] and 0 < about["heights_known"] < about["counts"]["building"]
    west, south, east, north = 76.6, 28.1, 77.3, 28.7
    import math
    with sqlite3.connect(f"{(land.DATA / land.FILE).as_uri()}?mode=ro", uri=True) as db:
        rows = db.execute("select z, x, y from tiles").fetchall()
    assert len(rows) > 500
    for z, x, y in rows:
        if z >= 12:
            lon, lat = (x + .5) / 2 ** z * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + .5) / 2 ** z))))
            assert west < lon < east and south < lat < north, (z, x, y)


def test_a_tile_is_a_packed_vector_tile(tiles):
    z = 14
    import math
    x, y = int((77.0266 + 180) / 360 * 2 ** z), int((1 - math.asinh(math.tan(math.radians(28.4595))) / math.pi) / 2 * 2 ** z)
    raw = gzip.decompress(tiles.tile(z, x, y))
    for layer in (b"building", b"main", b"minor", b"land"):
        assert layer in raw
    assert tiles.tile(z, 0, 0) is None
