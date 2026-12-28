"""The /v1 addresses, added to the existing server: same sign-in, same roles. Without the V1 database they answer 503 and the rest works."""
from contextlib import contextmanager
from datetime import date
from functools import cached_property
from typing import Literal

from fastapi import Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, TimeoutError

from api_service import Refused
from v1 import db, hospitals, preview
from v1.providers import EMPTY_NOTE, Answer
from v1.providers.cesium import Maps
from v1.providers.google import GoogleRoutes
from v1.providers.osrm import Osrm
from v1.providers.tomtom import Feed, TomTomFlow, TomTomIncidents
from v1.providers.web import Limit, Web
from v1.roads import CFG, DATA
from v1.settings import settings
from v1.tracking import Tracker

PERMISSION = "TomTom's terms need a written agreement for ambulance use, so its data is not shown (other/docs/tomtom_terms.md)"
TRAFFIC_ROLES = ("operator", "authority", "ambulance_service")
secret = lambda s: s.get_secret_value() if s else None


class Hub:
    """Everything V1 is made of, each part made when it is first needed."""

    def __init__(self, config=None):
        self.config = config or settings()

    @cached_property
    def cache(self):
        return db.Cache(self.config.cache())

    @cached_property
    def tomtom(self):
        rule = CFG["tomtom"]
        return Web("tomtom", secret(self.config.tomtom_key), Limit("tomtom", rule["per_minute"], rule["per_day"], self.cache), self.cache)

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
        return GoogleRoutes(Web("google", secret(self.config.google_key), Limit("google", 10, 100, self.cache)))

    @cached_property
    def router(self):
        return Osrm(self.config.osrm_base_url)

    @cached_property
    def maps(self):
        return Maps(CFG, secret(self.config.cesium_token))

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

    def status(self):
        """What is there, without asking any paid service. "configured" is not "working": see dev.ps1 verify for that."""
        try:
            with self.database() as s:
                postgis = s.execute(text("SELECT split_part(postgis_version(), ' ', 1)")).scalar()
                database = {"state": "working", "postgis": postgis}
        except Refused as error:
            database = {"state": "not running", "why": error.detail}
        first = CFG["centre"]
        key = lambda k, more="": ("configured" + more) if k else "not configured"
        return {"database": database, "cache": {"state": "working" if self.cache.alive() else "not running"},
                "routing": {"state": "working" if self.router.nearest(first["lat"], first["lon"]).ok else "not running", "source": "OpenStreetMap, without traffic"},
                "tomtom": {"state": key(self.config.tomtom_key), "shown": self.config.tomtom_display_approved, "why": None if self.config.tomtom_display_approved else PERMISSION},
                "google": {"state": key(self.config.google_key), "shown": False, "why": "Google's content may not be used with another map"},
                "cesium": {"state": key(self.config.cesium_token)}, "here": {"state": "optional, not used"}}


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
    version: int = Field(0, ge=0, le=2**31 - 1)


Id = lambda **more: Query(pattern=r"^H\d{3}$", **more)


def add(app, user, hub):
    @app.get("/v1/status")
    def status(who=Depends(user)):
        return hub.status()

    @app.get("/v1/map/config")
    def map_config(who=Depends(user)):
        return hub.maps.map_config()

    @app.get("/v1/map/roads")
    def map_roads(who=Depends(user)):
        if not (DATA / "map_roads.geojson").exists():
            raise Refused(503, "the Gurugram road map is not made yet: run backend/scripts/dev.ps1 map")
        return FileResponse(DATA / "map_roads.geojson", media_type="application/geo+json")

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
