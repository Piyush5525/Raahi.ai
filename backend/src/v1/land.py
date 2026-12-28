"""The background of our own map: buildings, parks, water, land use, railways, every road and the names of sectors, as vector tiles made on this computer.

    python backend/src/v1/land.py fetch     # one download from OpenStreetMap's free query service, only what is missing -> osm_*.json
    python backend/src/v1/land.py build     # -> backend/data/gurugram/city.tiles, a file that the server reads

No map company is asked, now or later: the screens get the tiles from our own server. Map data (c) OpenStreetMap contributors, ODbL 1.0.
Nothing is filled in. A building without a height in OpenStreetMap has none here either, and a sector without a name has no name.
"""
import gzip
import json
import re
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v1 import roads  # noqa: E402

DATA, FILE = roads.DATA, "city.tiles"
ZOOMS = (9, 15)  # the screens enlarge the last one
STOREY_M = 3.2  # ASSUMPTION: how high one storey is, used only where OpenStreetMap gives the number of storeys
MAIN, MINOR = ("motorway", "trunk", "primary", "secondary", "tertiary"), ("unclassified", "residential", "living_street", "road")


def queries(b):
    return {
        "buildings": f'way["building"]({b});relation["building"]["type"="multipolygon"]({b});',
        "land": f'nwr["leisure"~"^(park|garden|golf_course|pitch|playground|stadium|sports_centre|nature_reserve)$"]({b});nwr["natural"~"^(water|wood|scrub|grassland|wetland|heath)$"]({b});'
                f'nwr["landuse"]({b});way["waterway"~"^(river|canal|stream|drain)$"]({b});nwr["water"]({b});nwr["amenity"~"^(hospital|university|college|school)$"]({b});way["railway"~"^(rail|subway|light_rail)$"]({b});',
        "places": f'nwr["place"]({b});nwr["boundary"="administrative"]["name"]["admin_level"~"^(9|10|11)$"]({b});nwr["railway"~"^(station|halt)$"]({b});nwr["station"]({b});'}


def fetch():
    for name, query in queries(roads.box()).items():
        file = DATA / f"osm_{name}.json"
        if not file.exists():
            file.write_bytes(roads.ask(f"[out:json][timeout:240];({query});out tags geom;"))
        print(name, file.stat().st_size // 1000, "kB", flush=True)


def shape_of(item):
    """The mapped outline or line. None when the map has only part of it."""
    from shapely import make_valid
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import polygonize, unary_union

    if item["type"] == "node":
        return Point(item["lon"], item["lat"])
    line = lambda g: [(p["lon"], p["lat"]) for p in g if p]
    if item["type"] == "way":
        points = line(item.get("geometry", ()))
        if len(points) > 3 and points[0] == points[-1]:
            found = Polygon(points)
            return found if found.is_valid else make_valid(found)
        return LineString(points) if len(points) > 1 else None
    rings = {"outer": [], "inner": []}
    for m in item.get("members", ()):
        points = line(m.get("geometry", ()))
        if m["type"] == "way" and len(points) > 1:
            rings["inner" if m.get("role") == "inner" else "outer"].append(LineString(points))
    outer = unary_union(list(polygonize(unary_union(rings["outer"])))) if rings["outer"] else None
    if outer is None or outer.is_empty:
        return None
    return outer.difference(unary_union(list(polygonize(unary_union(rings["inner"]))))) if rings["inner"] else outer


def height(tags):
    """Metres, only from what OpenStreetMap says about this building. None: not known."""
    said = re.match(r"\s*(\d+(?:\.\d+)?)\s*(m|metres?|meters?)?\s*$", str(tags.get("height", "")))
    if said and 1 < float(said[1]) < 400:
        return float(said[1])
    storeys = re.match(r"\s*(\d+)(\.\d+)?\s*$", str(tags.get("building:levels", "")))
    return round(int(storeys[1]) * STOREY_M, 1) if storeys and 0 < int(storeys[1]) < 100 else None


def land_kind(tags):
    """What colour a piece of land gets. None: not drawn."""
    leisure, natural, use, amenity = (tags.get(k) for k in ("leisure", "natural", "landuse", "amenity"))
    if natural == "water" or "water" in tags or use in ("basin", "reservoir"):
        return "water"
    if natural == "wetland":
        return "wetland"
    if leisure in ("park", "garden", "nature_reserve", "golf_course") or use in ("recreation_ground", "village_green"):
        return "park"
    if leisure in ("pitch", "playground", "stadium", "sports_centre"):
        return "sport"
    if natural in ("wood", "scrub") or use == "forest":
        return "wood"
    if use in ("grass", "meadow") or natural in ("grassland", "heath"):
        return "grass"
    if amenity == "hospital":
        return "hospital"
    if amenity in ("school", "college", "university") or use == "education":
        return "school"
    return {"residential": "homes", "commercial": "shops", "retail": "shops", "industrial": "industry", "construction": "site", "farmland": "farm", "farmyard": "farm", "orchard": "farm"}.get(use)


def place_kind(tags):
    name = tags.get("name:en") or tags.get("name") or ""
    if tags.get("railway") in ("station", "halt") or "station" in tags:
        return "station"
    if re.fullmatch(r"(HUDA )?Sector[ -]?\d+[ -]?[A-Z]?", name, re.I):
        return "sector"
    return {"city": "city", "town": "city", "village": "village", "suburb": "area", "quarter": "area", "neighbourhood": "area", "locality": "area"}.get(tags.get("place"))


def outline():
    from shapely.geometry import shape

    found = json.loads((DATA / "boundary.geojson").read_text(encoding="utf-8"))
    return shape(found["features"][0]["geometry"] if "features" in found else found.get("geometry") or found)


def read(name):
    return json.loads((DATA / f"osm_{name}.json").read_bytes())["elements"]


def layers():
    """{layer: ([(shape, properties)], first zoom)}, all inside Gurugram district."""
    from shapely import prepare
    from shapely.geometry import LineString

    city = outline()
    prepare(city)
    out = {k: ([], z) for k, z in (("land", 9), ("rail", 11), ("stream", 12), ("main", 9), ("minor", 12), ("service", 14), ("building", 14), ("place", 9))}

    def add(layer, shape, **more):
        if shape is None or shape.is_empty:
            return
        if not city.contains(shape):
            shape = shape.intersection(city)
            if shape.is_empty:
                return
        out[layer][0].append((shape, {k: v for k, v in more.items() if v is not None}))

    solid = lambda s: s is not None and s.geom_type in ("Polygon", "MultiPolygon")
    for item in read("land"):
        tags, shape = item["tags"], shape_of(item)
        if solid(shape) and (kind := land_kind(tags)):
            add("land", shape, kind=kind, name=tags.get("name:en") or tags.get("name"))
        elif shape is not None and shape.geom_type == "LineString":
            if tags.get("railway"):
                add("rail", shape, kind=tags["railway"], name=tags.get("name"), up=int(tags.get("bridge") not in (None, "no")))
            elif tags.get("waterway"):
                add("stream", shape, kind=tags["waterway"], name=tags.get("name"))
    for item in read("buildings"):
        shape, tags = shape_of(item), item["tags"]
        if solid(shape):
            add("building", shape, h=height(tags), name=tags.get("name:en") or tags.get("name"))
    for number, tags, line in roads.read_ways():
        kind = tags.get("highway", "").removesuffix("_link")
        layer = "main" if kind in MAIN else "minor" if kind in MINOR else "service"
        lift = tags.get("layer", "")
        add(layer, LineString(line), kind=kind, name=tags.get("name:en") or tags.get("name"), ref=tags.get("ref"), link=int(tags.get("highway", "").endswith("_link")),
            up=int(tags.get("bridge") not in (None, "no")), under=int(tags.get("tunnel") not in (None, "no")), lift=int(lift) if re.fullmatch(r"-?\d", lift) else 0,
            side=int(tags.get("service") is None and kind == "service"), way=tags.get("oneway") == "yes" and 1 or 0)
    # the same sector is often mapped twice, as a point and as an outline: the point wins, because a person put it there for the name
    seen = {}
    for item in sorted(read("places"), key=lambda e: e["type"] != "node"):
        tags, kind = item["tags"], place_kind(item["tags"])
        name = re.sub(r"^HUDA (?=Sector)", "", (tags.get("name:en") or tags.get("name") or "").strip())
        shape = shape_of(item) if kind and name else None
        if shape is None or shape.is_empty:
            continue
        at = shape.representative_point()
        near = seen.setdefault(name.lower().removesuffix(" station"), [])
        if city.contains(at) and all(at.distance(p) > 0.02 for p in near):
            near.append(at)
            add("place", at, kind=kind, name=name)
    return out


def merge(files, target, about):
    """One file of tiles out of one file for each layer. A vector tile is a list of layers, so tiles of one place can simply follow each other."""
    tiles = {}
    for file in files:
        with sqlite3.connect(file) as source:
            for z, x, y, data in source.execute("SELECT zoom_level, tile_column, tile_row, tile_data FROM tiles"):
                tiles.setdefault((z, x, 2 ** z - 1 - y), []).append(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
        source.close()
    new = target.with_suffix(".new")
    new.unlink(missing_ok=True)
    base = sqlite3.connect(new)
    base.execute("CREATE TABLE tiles (z INTEGER, x INTEGER, y INTEGER, data BLOB, PRIMARY KEY (z, x, y)) WITHOUT ROWID")
    base.execute("CREATE TABLE about (what TEXT PRIMARY KEY, value TEXT)")
    base.executemany("INSERT INTO tiles VALUES (?, ?, ?, ?)", ((*k, gzip.compress(b"".join(v), 9, mtime=0)) for k, v in tiles.items()))
    base.executemany("INSERT INTO about VALUES (?, ?)", [(k, json.dumps(v)) for k, v in about.items()])
    base.commit()
    base.close()
    new.replace(target)
    return len(tiles)


def build():
    import geopandas
    import pyogrio

    found = layers()
    buildings = found["building"][0]
    about = {"made": date.today().isoformat(), "zooms": ZOOMS, "counts": {k: len(v[0]) for k, v in found.items()}, "heights_known": sum("h" in p for _, p in buildings),
             "places": dict(Counter(p["kind"] for _, p in found["place"][0]))}
    with tempfile.TemporaryDirectory(dir=DATA) as folder:
        files = []
        for name, (rows, first) in found.items():
            if not rows:
                continue
            frame = geopandas.GeoDataFrame([p for _, p in rows], geometry=[s for s, _ in rows], crs=4326).explode(index_parts=False)
            want = {"land": "Polygon", "building": "Polygon", "place": "Point"}.get(name, "LineString")
            frame = frame[frame.geom_type == want]
            files.append(Path(folder) / f"{name}.mbtiles")
            pyogrio.write_dataframe(frame, files[-1], driver="MBTiles", layer=name, dataset_options={"MINZOOM": first, "MAXZOOM": ZOOMS[1], "MAX_SIZE": 5_000_000, "MAX_FEATURES": 200_000, "NAME": name})
            print(name, len(frame), flush=True)
        about["tiles"] = merge(files, DATA / FILE, about)
    print(json.dumps(about), (DATA / FILE).stat().st_size // 1_000_000, "MB")


class Tiles:
    """Reads the file for the server. Without the file there are no tiles, and the screens draw the plain road map."""

    def __init__(self, path=None):
        self.path = path or DATA / FILE

    def _ask(self, query, values=()):
        if not self.path.exists():
            return []
        base = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
        try:
            return base.execute(query, values).fetchall()
        finally:
            base.close()

    def about(self):
        rows = {k: json.loads(v) for k, v in self._ask("SELECT what, value FROM about")}
        return {"ready": bool(rows), **rows}

    def tile(self, z, x, y):
        """A vector tile, compressed with gzip, or None where nothing is mapped."""
        found = self._ask("SELECT data FROM tiles WHERE z = ? AND x = ? AND y = ?", (z, x, y))
        return found[0][0] if found else None


if __name__ == "__main__":
    {"fetch": fetch, "build": build}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
