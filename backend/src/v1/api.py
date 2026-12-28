"""The /v1 addresses, added to the existing server: same sign-in, same roles. Without the V1 database they answer 503 and the rest works."""
import time
from contextlib import contextmanager
from datetime import date
from functools import cached_property
from typing import Annotated, Literal

from fastapi import Depends, Path, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import shape
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, TimeoutError

from api_service import Refused
from v1 import db, hospitals, preview, sources
from v1.providers import EMPTY_NOTE, Answer
from v1.land import Tiles
from v1.providers.cesium import Maps
from v1.providers.google import GoogleRoutes
from v1.providers.mapbox import MapboxRoutes
from v1.providers.mappls import Mappls
from v1.providers.osrm import Osrm
from v1.providers.tomtom import Feed, TomTomFlow, TomTomIncidents
from v1.providers.web import Limit, Web
from v1.roads import CFG, DATA
from v1.settings import NOT_CHOSEN, OFF, settings
from v1.tracking import Tracker

PERMISSION = "TomTom's terms need a written agreement for ambulance use, so its data is not shown (other/docs/tomtom_terms.md)"
TRAFFIC_ROLES = ("operator", "authority", "ambulance_service")
secret = lambda s: s.get_secret_value() if s else None


class Hub:
    """Everything V1 is made of, each part made when it is first needed."""

    def __init__(self, config=None, mode="demo"):
        self.config, self.mode = config or settings(), mode
        self.known_edges, self.edges_at = {}, float("-inf")

    def _web(self, name, key):
        return Web(name, secret(key), Limit(name, **CFG["limits"][name], cache=self.cache), told=self.health.told, off=self.off(name))

    def off(self, name):
        """Why this provider may not be asked, or nothing."""
        return "" if self.config.permits(name) else OFF if self.config.zero_cost else NOT_CHOSEN

    @cached_property
    def openings(self):
        """How often each paid map may still be opened: the browser asks before it loads one."""
        return {kind: (name, Limit(limit, **CFG["limits"][limit], cache=self.cache)) for kind, name, limit in (("google", "google_maps", "google_maps"), ("mapbox", "mapbox", "mapbox_map"), ("cesium", "cesium", "cesium"))}

    @cached_property
    def health(self):
        return sources.Health(self.database)

    @cached_property
    def cache(self):
        return db.Cache(self.config.cache())

    @cached_property
    def tomtom(self):
        rule = CFG["tomtom"]
        return Web("tomtom", secret(self.config.tomtom_key), Limit("tomtom", rule["per_minute"], rule["per_day"], self.cache), self.cache, off=self.off("tomtom"))

    @cached_property
    def traffic(self):
        return TomTomFlow(self.tomtom)

    @cached_property
    def incidents(self):
        return TomTomIncidents(self.tomtom)

    @cached_property
    def feed(self):
        return Feed(lambda: self.incidents.incidents(CFG["bbox"]), CFG["tomtom"]["stale_after_s"])

    @cached_property
    def google(self):  # for a screen of its own, never on our maps
        return GoogleRoutes(self.google_web)

    @cached_property
    def google_web(self):
        return self._web("google", self.config.google_key)

    @cached_property
    def mapbox_web(self):
        return self._web("mapbox", self.config.mapbox_token)

    @cached_property
    def mapbox(self):
        return MapboxRoutes(self.mapbox_web)

    @cached_property
    def mappls_web(self):
        return self._web("mappls", self.config.mappls_key)

    @cached_property
    def mappls(self):
        return Mappls(self.mappls_web)

    @cached_property
    def router(self):
        return Osrm(self.config.osrm_base_url)

    @cached_property
    def maps(self):
        browser, routes = secret(self.config.google_browser_key), secret(self.config.google_key)
        if browser and browser == routes:  # the key of a paid service must never reach a screen
            browser = None
        mapbox = secret(self.config.mapbox_token)
        if mapbox and not mapbox.startswith("pk."):  # only a public token is made for browsers
            mapbox = None
        off = {kind: self.off(name) for kind, name in (("google", "google_maps"), ("mapbox", "mapbox"), ("cesium", "cesium"), ("mappls", "mappls")) if not self.config.permits(name)}
        return Maps(CFG, None if "cesium" in off else secret(self.config.cesium_token), None if "google" in off else browser, self.config.google_map_id, self.mode,
                    None if "mapbox" in off else mapbox, off)

    def browser_may(self):
        """The outside map services that a page may load from; the server's page rules (CSP) stop everything else in the browser itself."""
        return frozenset(n for n in ("google_maps", "mapbox", "cesium") if self.config.permits(n))

    @cached_property
    def tracker(self):
        return Tracker(db.session, self.cache)

    @contextmanager
    def database(self):
        try:
            with db.session() as s, s.begin():
                yield s
        except LookupError as error:
            raise Refused(503, str(error)) from None
        except (OperationalError, TimeoutError):
            raise Refused(503, "the V1 database is not running: run backend/scripts/dev.ps1 services") from None

    def edges(self):
        """{hospital: outline} of the boundaries that an operator verified, as shapes of longitude and latitude. Empty if nobody has, or without the database."""
        if time.monotonic() - self.edges_at > 60:
            self.edges_at = time.monotonic()
            try:
                with self.database() as s:
                    self.known_edges = {b["hospital_id"]: shape(b["geometry"]) for b in hospitals.boundaries(s) if b["status"] == "verified"}
            except Refused:
                pass
        return self.known_edges

    def status(self):
        """What is there, without asking any paid service. "configured" is not "working": see dev.ps1 verify for that."""
        try:
            with self.database() as s:
                postgis = s.execute(text("SELECT split_part(postgis_version(), ' ', 1)")).scalar()
                database = {"state": "working", "postgis": postgis}
        except Refused as error:
            database = {"state": "not running", "why": error.detail}
        first = CFG["centre"]
        key = lambda k, name: "switched off" if not self.config.permits(name) else "configured" if k else "not configured"
        return {"database": database, "cache": {"state": "working" if self.cache.alive() else "not running"},
                "routing": {"state": "working" if self.router.nearest(first["lat"], first["lon"]).ok else "not running", "source": "OpenStreetMap, without traffic"},
                "tomtom": {"state": key(self.config.tomtom_key, "tomtom"), "shown": self.config.tomtom_display_approved, "why": None if self.config.tomtom_display_approved else PERMISSION},
                "google": {"state": key(self.config.google_key, "google"), "shown": False, "why": "Google's content may not be used with another map"},
                "cesium": {"state": key(self.config.cesium_token, "cesium")}, "here": {"state": "optional, not used"}}


class Access(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=300)
    status: Literal["unverified", "verified", "rejected"]
    lat: float | None = Field(None, ge=-90, le=90, allow_inf_nan=False)
    lon: float | None = Field(None, ge=-180, le=180, allow_inf_nan=False)
    label: str | None = None
    source: str | None = None
    verified_on: date | None = None
    notes: str | None = None
    from_feature: int | None = Field(None, ge=1, le=2**31 - 1)
    restrictions: str | None = None
    emergency_access: bool | None = None
    version: int = Field(0, ge=0, le=2**31 - 1)


class Boundary(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=300)
    status: Literal["verified", "rejected"]
    from_feature: int = Field(ge=1, le=2**31 - 1)
    source: str = Field(min_length=3)
    verified_on: date
    notes: str | None = None
    version: int = Field(0, ge=0, le=2**31 - 1)


Id = lambda **more: Query(pattern=r"^H\d{3}$", **more)


def add(app, user, hub):
    @app.get("/v1/status")
    def status(who=Depends(user)):
        return hub.status()

    @app.get("/v1/map/config")
    def map_config(who=Depends(user)):
        return hub.maps.map_config()

    @app.post("/v1/map/open/{kind}")
    def open_map(kind: Literal["google", "mapbox", "cesium"], who=Depends(user)):
        """A screen asks this before it loads a map that is counted by its provider. Over our own limit the answer is no, and our own map stays."""
        name, limit = hub.openings[kind]
        if hub.off(name):
            raise Refused(409, f"This map is {hub.off(name)}")
        if not limit.allows():
            raise Refused(429, "Our own limit for this map is reached")
        return {"today": limit.used(), "per_day": limit.per_day}

    @app.get("/v1/map/roads")
    def map_roads(who=Depends(user)):
        if not (DATA / "map_roads.geojson").exists():
            raise Refused(503, "the Gurugram road map is not made yet: run backend/scripts/dev.ps1 map")
        return FileResponse(DATA / "map_roads.geojson", media_type="application/geo+json")

    tiles = Tiles()

    @app.get("/v1/map/city")
    def city_map(who=Depends(user)):
        """Whether our own detailed map was made, and what is in it."""
        return tiles.about()

    @app.get("/v1/map/tiles/{z}/{x}/{y}")
    def city_tile(z: int, x: int, y: int, who=Depends(user)):
        found = tiles.tile(z, x, y) if 0 <= z <= 22 and 0 <= x < 2 ** z and 0 <= y < 2 ** z else None
        if found is None:
            return Response(status_code=204, headers={"Cache-Control": "private, max-age=3600"})
        return Response(found, media_type="application/vnd.mapbox-vector-tile", headers={"Content-Encoding": "gzip", "Cache-Control": "private, max-age=86400"})

    @app.get("/v1/map/places")
    def map_places(who=Depends(user)):
        """Names of junctions, stations and stops from OpenStreetMap. A road map that was made before they existed has none: then the map shows none."""
        if not (DATA / "map_places.geojson").exists():
            return {"type": "FeatureCollection", "features": []}
        return FileResponse(DATA / "map_places.geojson", media_type="application/geo+json")

    @app.get("/v1/hospitals")
    def all_hospitals(who=Depends(user), search: str = Query("", max_length=80), lat: float | None = Query(None, ge=-90, le=90),
                      lon: float | None = Query(None, ge=-180, le=180), within_m: float | None = Query(None, gt=0, le=100_000)):
        with hub.database() as s:
            return {"hospitals": hospitals.hospitals(s, search, None if lat is None or lon is None else (lat, lon), within_m)}

    @app.get("/v1/hospitals/features")
    def all_features(who=Depends(user), hospital_id: str | None = Id(default=None)):
        with hub.database() as s:
            return hospitals.features(s, hospital_id)

    @app.post("/v1/hospitals/{hospital_id}/access/{kind}")
    def check_access(hospital_id: str, kind: str, body: Access, who=Depends(user)):
        with hub.database() as s:
            row, warnings = hospitals.check_access(s, hub.router, who, hospital_id, kind, **body.model_dump())
        return {"access": row, "warnings": warnings, "ambulance_routing": "disabled"}

    @app.get("/v1/hospitals/boundaries")
    def boundaries(who=Depends(user)):
        with hub.database() as s:
            return {"boundaries": hospitals.boundaries(s)}

    @app.post("/v1/hospitals/{hospital_id}/boundary")
    def check_boundary(hospital_id: Annotated[str, Path(pattern=r"^H\d{3}$")], body: Boundary, who=Depends(user)):
        with hub.database() as s:
            found = hospitals.check_boundary(s, who, hospital_id, **body.model_dump())
        hub.edges_at = float("-inf")
        return {"boundary": found, "ambulance_routing": "disabled"}

    @app.get("/v1/providers")
    def providers(who=Depends(user)):
        return {"providers": sources.listing(hub), "incident_sources": sources.incident_sources(hub)}

    @app.post("/v1/providers/{name}/check")
    def check_provider(name: str, who=Depends(user)):
        if who[1] not in ("operator", "authority"):
            raise Refused(403, "only an operator or authority may ask a provider for a check")
        if name not in sources.CHECKS:
            raise Refused(404, "this provider cannot be checked from the server")
        if hub.off(name):
            raise Refused(409, f"{sources.ABOUT[name]['name']} is {hub.off(name)}")
        if not hub.health.may_check(name):
            raise Refused(429, "checked a moment ago; each check is a counted request, so wait 5 minutes")
        sources.CHECKS[name](hub)
        return next(p for p in sources.listing(hub) if p["id"] == name)

    @app.get("/v1/routes/preview")
    def route_preview(origin: str = Id(), destination: str = Id(), who=Depends(user)):
        with hub.database() as s:
            found = {h["hospital_id"]: h for h in hospitals.hospitals(s)}
        if origin not in found or destination not in found:
            raise Refused(404, "no such hospital")
        return preview.preview(hub.router, hub.cache, found[origin], found[destination])

    def permitted(who, provider="tomtom"):
        if who[1] not in TRAFFIC_ROLES:
            raise Refused(403, "live traffic is for the operator, the ambulance service and the authority")
        return None if hub.config.tomtom_display_approved else Answer(provider, "not_permitted", why=PERMISSION).public()

    @app.get("/v1/traffic/flow")
    def flow(who=Depends(user), lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
        if not hospitals.inside(lat, lon):
            raise Refused(422, "that place is outside Gurugram")
        return permitted(who) or hub.traffic.flow(lat, lon).public()

    @app.get("/v1/traffic/incidents")
    def incidents(who=Depends(user)):
        found = permitted(who)
        if not found:
            answer = hub.feed.now() if hub.config.tomtom_polling else hub.incidents.incidents(CFG["bbox"])
            found = answer.public() if answer else Answer("tomtom", "unavailable", why="not asked yet").public()
        return {**found, "note": EMPTY_NOTE}
