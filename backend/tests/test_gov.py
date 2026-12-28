"""Government data: read, judged, imported and taken back. All records here are MADE UP for the tests; none is a government record."""
import json
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v1 import db, gov
from v1 import settings as v1_settings

NOW = date.today()
WEST, EAST = [77.04, 28.44], [77.05, 28.44]
ROAD = shapely.LineString([WEST, EAST])


def write(folder, features, kind="roads", name="made-up.geojson", **more):
    path = folder / name
    if name.endswith("json"):
        path.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": g and shapely.geometry.mapping(g)} for p, g in features]}), encoding="utf-8")
    m = {"name": "made up for a test", "publisher": "nobody", "kind": kind, "source_url": "https://example.org/x", "attribution": "nobody", "observed_on": NOW.isoformat(), "licence": "TEST", "licence_url": "https://example.org/l", **more}
    note = folder / "manifest.yaml"
    note.write_text(json.dumps({k: v for k, v in m.items() if v is not None}), encoding="utf-8")
    return path, gov.manifest(note)


def test_it_is_off_and_says_so(tmp_path):
    assert gov.RULE["enabled"] is False and gov.RULE["allowed_hosts"] == []
    path, m = write(tmp_path, [({"n": 1}, ROAD)])
    with pytest.raises(gov.Wrong, match="importing is off"):
        gov.save(path, m, "operator", *gov.prepare(path, m, []))


@pytest.mark.parametrize("more, word", [({"licence": None}, "no permission"), ({"licence_url": None}, "no permission"), ({"licence": None, "licence_url": None, "permission_ref": "GMDA/1"}, None)])
def test_seeing_a_map_is_no_permission(tmp_path, more, word):
    _, m = write(tmp_path, [], **more)
    if word:
        with pytest.raises(gov.Wrong, match=word):
            gov.permitted(m)
    else:
        assert "GMDA/1" in gov.permitted(m)


@pytest.mark.parametrize("more", [{"publisher": None}, {"observed_on": None}, {"observed_on": (NOW + timedelta(days=3)).isoformat()}, {"kind": "signals"}, {"source_url": "ftp://x"}, {"fields": {"speed": "a"}}])
def test_a_manifest_must_be_complete(tmp_path, more):
    with pytest.raises(gov.Wrong):
        write(tmp_path, [], **more)


def test_every_record_left_out_is_counted_with_its_reason(tmp_path):
    swapped = shapely.LineString([WEST[::-1], EAST[::-1]])
    path, m = write(tmp_path, [({"n": 1}, ROAD), ({"n": 1}, ROAD), ({"n": 2}, None), ({"n": 3}, shapely.Point(77.04, 28.44)), ({"n": 4}, shapely.LineString([(72, 19), (72.1, 19)])), ({"n": 5}, swapped)])
    features, report = gov.prepare(path, m, [])
    assert len(features) == 1 and report["left_out"] == {"the same record twice": 1, "no geometry": 1, "Point, which is no geometry for roads": 1, "outside our area": 1, "outside our area, latitude and longitude may be swapped": 1}


def test_a_broken_area_is_repaired_and_that_is_said(tmp_path):
    bow = shapely.Polygon([(77.04, 28.44), (77.05, 28.45), (77.05, 28.44), (77.04, 28.45)])
    path, m = write(tmp_path, [({}, bow)], kind="boundary")
    features, report = gov.prepare(path, m)
    assert features[0]["geometry"].is_valid and report["left_out"] == {"repaired, not left out": 1}


def test_other_coordinates_are_turned_and_unknown_ones_refused(tmp_path):
    path, m = write(tmp_path, [({}, gov.flat(ROAD))], crs="EPSG:32643")
    x, y = gov.prepare(path, m, [])[0][0]["geometry"].coords[0]
    assert (round(x, 6), round(y, 6)) == tuple(WEST)
    table = tmp_path / "made-up.csv"
    table.write_text("n,y,x\nA,28.44,77.04\nB,,\n", encoding="utf-8")
    _, m = write(tmp_path, [], kind="hospitals", name="x.csv", csv={"lat": "y", "lon": "x"})
    with pytest.raises(gov.Wrong, match="coordinate system is not known"):
        gov.prepare(table, m)
    features, report = gov.prepare(table, {**m, "crs": "EPSG:4326"})
    assert len(features) == 1 and report["left_out"] == {"no geometry": 1}


@pytest.mark.parametrize("name", ["made-up.shp", "made-up.gpkg"])
def test_shapefile_and_geopackage(tmp_path, name):
    import geopandas

    geopandas.GeoDataFrame({"owner": ["GMDA", None]}, geometry=[gov.flat(ROAD), gov.flat(shapely.LineString([WEST, [77.04, 28.45]]))], crs=32643).to_file(tmp_path / name)
    _, m = write(tmp_path, [], name=name, fields={"owner": "owner"})
    features, _ = gov.prepare(tmp_path / name, m, [])
    assert [f["said"] for f in features] == [{"owner": "GMDA"}, {}]


def test_a_road_is_known_by_place_and_direction():
    beside = shapely.transform(ROAD, lambda xy: xy + [0, 0.00005])  # about 6 m north
    far, across = shapely.transform(ROAD, lambda xy: xy + [0, 0.0005]), shapely.LineString([[77.045, 28.435], [77.045, 28.445]])
    found = gov.match([ROAD.reverse(), beside, far, across], [(7, ROAD)])
    assert found[0] == (1.0, [7]) and found[1] == (1.0, [7]) and found[2] == (0.0, []) and found[3][0] < 0.1


def test_an_old_survey_or_a_building_site_is_never_a_closure():
    old = NOW - timedelta(days=400)
    assert gov.standing("road_condition", old, {"closure": "closed"}) == "history"
    assert gov.standing("road_condition", NOW, {"closure": "closed"}) == gov.standing("road_condition", NOW, {"construction": "yes"}) == "to be checked by an operator"
    assert gov.standing("road_condition", NOW, {"closure": "closed", "valid_until": (NOW - timedelta(days=1)).isoformat()}) == "history"
    assert gov.standing("roads", NOW, {"owner": "GMDA"}) == "for information"


def test_hospitals_are_compared_and_never_moved():
    at = lambda name, lat, lon: {"said": {"name": name}, "geometry": shapely.Point(lon, lat)}
    ours = [{"hospital_id": "H1", "name": "Made Up Hospital", "lat": 28.44, "lon": 77.04}, {"hospital_id": "H2", "name": "Other Clinic", "lat": 28.45, "lon": 77.05}]
    same, twins = gov.compare_hospitals([at("MADE-UP HOSPITAL, Gurugram", 28.441, 77.04), at("Made up", 28.4411, 77.04), at("Third Place", 28.45, 77.05)], ours)
    assert same[0]["metres_apart"] == pytest.approx(111, abs=2) and same[1]["found"] is None and len(twins) == 1
    assert ours[0]["lat"] == 28.44


def test_a_service_is_asked_only_with_permission_and_on_its_list(monkeypatch):
    asked, page = [], {"type": "FeatureCollection", "features": [{"properties": {"n": 1}, "geometry": shapely.geometry.mapping(ROAD)}]}

    def reply(request):
        asked.append(request)
        return httpx.Response(200, json={**page, "exceededTransferLimit": len(asked) == 1})
    client = httpx.Client(transport=httpx.MockTransport(reply))
    m = {"service_url": "https://gis.example.org/x/FeatureServer/0", "permission_ref": "letter 1"}
    with pytest.raises(gov.Wrong):
        gov.service(m, client)
    monkeypatch.setitem(gov.RULE, "enabled", True)
    with pytest.raises(gov.Wrong, match="allowed_hosts"):
        gov.service(m, client)
    monkeypatch.setitem(gov.RULE, "allowed_hosts", ["gis.example.org"])
    with pytest.raises(gov.Wrong, match="written permission"):
        gov.service({**m, "permission_ref": None}, client)
    assert not asked and len(gov.service(m, client)[0]) == 2 and asked[1].url.params["resultOffset"] == "1"
    with pytest.raises(gov.Wrong, match="Nothing is tried around it"):
        gov.service(m, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403, json={}))))


# ---- with a database made for the test ----------------------------------------------------------

def test_import_twice_and_undo(tmp_path, monkeypatch):
    from test_live import ROOT, reachable
    from test_postgres import scratch

    if not reachable():
        pytest.skip("needs the database in Docker")
    from sqlalchemy import func, select, text
    from sqlalchemy.exc import IntegrityError

    from v1.models import AuditLog, GovDataset, GovFeature

    address, drop = scratch()
    monkeypatch.setenv("DATABASE_URL", address)
    alembic = lambda *a: subprocess.run([sys.executable, "-m", "alembic", "-c", str(ROOT / "alembic.ini"), *a], capture_output=True, env={**os.environ, "DATABASE_URL": address}).returncode
    try:
        assert alembic("upgrade", "head") == 0 and alembic("downgrade", "0002") == 0 and alembic("upgrade", "head") == 0
        assert alembic("check") == 0  # the tables are those that the models describe
        v1_settings.settings.cache_clear(), db.engine.cache_clear()
        monkeypatch.setitem(gov.RULE, "enabled", True)
        path, m = write(tmp_path, [({"own": "nobody", "shut": "yes"}, ROAD)], kind="road_condition", fields={"owner": "own", "closure": "shut"})
        number = gov.save(path, m, "operator", *gov.prepare(path, m, [(7, ROAD)]))
        with pytest.raises(gov.Wrong, match="already"):
            gov.save(path, m, "operator", *gov.prepare(path, m, []))
        with db.session() as s:
            f = s.scalar(select(GovFeature))
            assert (f.said, f.osm_ways, f.match_share, f.changes_routes) == ({"owner": "nobody", "closure": "yes"}, [7], 1.0, False)
            with pytest.raises(IntegrityError):
                s.execute(text("UPDATE gov_features SET changes_routes = true"))
        gov.undo(number, "operator", "a test")
        assert gov.datasets()[0]["status"] == "withdrawn"
        with db.session() as s:
            assert s.scalar(select(func.count()).select_from(GovFeature)) == 1 and [a.action for a in s.scalars(select(AuditLog).where(AuditLog.target_type == "gov_dataset").order_by(AuditLog.id))] == ["gov_import", "gov_undo"]
        assert gov.save(path, m, "operator", *gov.prepare(path, m, [])) != number
        assert alembic("downgrade", "0002") != 0  # not over records
    finally:
        db.engine().dispose()
        v1_settings.settings.cache_clear(), db.engine.cache_clear()
        drop()
