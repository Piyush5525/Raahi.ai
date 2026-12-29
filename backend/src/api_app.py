"""The web layer: FastAPI, served on 127.0.0.1 only. All rules are in api_service.py."""
import asyncio
import contextlib
import re
import traceback
from datetime import datetime
from typing import Literal

from fastapi import Depends, FastAPI, Header, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from api_service import Refused

MAX_BODY = 16_384
HEARTBEAT_S = 5


class Body(BaseModel):
    model_config = ConfigDict(extra="ignore", str_max_length=500)


class Login(Body):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class Point(Body):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)


class NewTrip(Body):
    origin: Point
    destination: Point


class Location(Body):
    seq: int = Field(ge=0)
    lat: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    lon: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    gps_lost: bool = False
    heading: float | None = Field(default=None, ge=0, le=360, allow_inf_nan=False)


class NewReport(Point):
    type: str = Field(max_length=32)
    passability: str = Field(max_length=16)
    direction: str = Field(default="unknown", max_length=8)
    road_id: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=300)
    observed_at: datetime | None = None
    report_id: str | None = Field(default=None, max_length=80)
    corrects: str | None = Field(default=None, max_length=80)
    stopped_or_passenger: bool = False
    ai_text: str | None = Field(default=None, max_length=280)


class TypedReport(Point):
    text: str = Field(max_length=280)


class Decision(Body):
    action: str = Field(pattern="^(request_evidence|open|partial|closed|close|uncertain|reopen)$")
    reason: str = Field(max_length=300)
    expected_version: int
    road: str | None = Field(None, max_length=200)  # to close or partly close: which road ...
    direction: str | None = Field(None, pattern="^(N|NE|E|SE|S|SW|W|NW|both)$")  # ... and which way


class GateMark(Body):
    state: str = Field(pattern="^(open|locked)$")
    reason: str = Field(max_length=300)
    expected_version: int


class DemoTraffic(Body):
    level: Literal["slow", "heavy", "clear"]
    road: str | None = Field(None, max_length=200)
    road_id: str | None = Field(None, max_length=100)


class Detour(Body):
    offer_id: int
    accept: bool


# What each map service may load into a page. Whatever is not listed for an approved service, the browser itself refuses to ask.
MAP_ADDRESSES = {
    "mapbox": {"img-src": "https://*.mapbox.com", "connect-src": "https://api.mapbox.com https://events.mapbox.com https://*.tiles.mapbox.com"},
    "google_maps": {"script-src": "https://maps.googleapis.com https://maps.gstatic.com", "style-src": "https://fonts.googleapis.com", "font-src": "https://fonts.gstatic.com",
                    "img-src": "https://*.googleapis.com https://*.gstatic.com https://*.google.com", "connect-src": "https://*.googleapis.com https://*.gstatic.com"},
    "cesium": {"img-src": "https://*.cesium.com http://*.virtualearth.net", "connect-src": "https://*.cesium.com http://*.virtualearth.net"}}


def page_rules(outside):
    """The page rules (CSP) of the screens with a map: our own server, and the approved services. No inline script, no eval."""
    rules = {"default-src": "'self'", "script-src": "'self' 'wasm-unsafe-eval'", "style-src": "'self' 'unsafe-inline'", "worker-src": "'self' blob:", "child-src": "blob:", "img-src": "'self' data: blob:",
             "font-src": "'self' data:", "frame-ancestors": "'none'", "base-uri": "'self'", "form-action": "'self'", "connect-src": "'self' data: blob: ws://127.0.0.1:* ws://localhost:*"}
    for name in sorted(outside):
        for rule, addresses in MAP_ADDRESSES[name].items():
            rules[rule] += " " + addresses
    return "; ".join(f"{k} {v}" for k, v in rules.items())


def create_app(service, extra=None):
    async def ticker():
        while True:  # unverified reports expire with time, without anyone asking
            await asyncio.sleep(5)
            await run_in_threadpool(service.sync)

    @contextlib.asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(ticker())
        yield
        task.cancel()

    app = FastAPI(title="Raahi.ai", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def guard(request, call_next):
        length = request.headers.get("content-length")
        if request.method == "POST" and (length is None or not length.isdigit() or int(length) > MAX_BODY):
            return JSONResponse({"detail": "request too large or without a length"}, status_code=413)
        try:
            response = await call_next(request)
        except Exception as error:
            if not request.url.path.startswith("/api/"):
                raise
            # an error's own words can hold what somebody typed about a patient, so only its kind and place are written
            last = traceback.extract_tb(error.__traceback__)[-1]
            print(f"error in {request.method} /api: {type(error).__name__} at {last.filename}:{last.lineno}", flush=True)
            response = JSONResponse({"detail": "something went wrong on the server"}, status_code=500)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:; "
            "connect-src 'self' ws://127.0.0.1:* ws://localhost:*")
        outside = getattr(app.state, "outside", frozenset())  # the map services that the owner approved; none in zero-cost mode
        if request.url.path in ("/", "/index.html") and getattr(app.state, "mapbox_page", False):
            response.headers["Content-Security-Policy"] = page_rules(outside)
            if "mapbox" in outside or "google_maps" in outside:
                response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"  # they check a key that is limited to addresses by it
        if request.url.path.startswith("/cesium/"):  # the files that the Cesium map loads by itself
            response.headers["Content-Security-Policy"] = page_rules(outside & {"cesium"})
        return response

    @app.exception_handler(Refused)
    async def refused(request, error):
        return JSONResponse({"detail": error.detail}, status_code=error.code)

    @app.exception_handler(RequestValidationError)
    async def wrong_fields(request, error):
        """Which field and why, never what was typed: that may be about a patient."""
        plain = lambda p: p if isinstance(p, int) or re.fullmatch(r"[a-z_]{1,40}", p) else "?"
        return JSONResponse({"detail": [{"type": e["type"], "loc": [plain(p) for p in e["loc"]], "msg": e["msg"]} for e in error.errors()]}, status_code=422)

    def user(authorization: str = Header(default="")):
        return service.who(authorization.removeprefix("Bearer ").strip())

    def decider(who=Depends(user)):
        if who[1] not in ("operator", "authority"):
            raise Refused(403, "only an operator or authority may see incidents")
        return who

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/login")
    def login(body: Login, request: Request):
        return service.login(body.username, body.password, request.client and request.client.host)

    @app.post("/trips", status_code=201)
    def start(body: NewTrip, who=Depends(user)):
        return service.start_trip(*who, (body.origin.lat, body.origin.lon),
                                  (body.destination.lat, body.destination.lon))

    @app.get("/trips/{trip_id}")
    def trip(trip_id: str, who=Depends(user)):
        return service.state(who[0], trip_id)

    @app.post("/trips/{trip_id}/location")
    def location(trip_id: str, body: Location, who=Depends(user)):
        return service.location(who[0], trip_id, body.lat, body.lon, body.gps_lost, body.seq, body.heading)

    @app.post("/trips/{trip_id}/end")
    def end(trip_id: str, who=Depends(user)):
        return service.end_trip(who[0], trip_id)

    @app.post("/trips/{trip_id}/detour")
    def detour(trip_id: str, body: Detour, who=Depends(user)):
        return service.detour(who[0], trip_id, body.offer_id, body.accept)

    @app.post("/trips/{trip_id}/keep")
    def keep(trip_id: str, who=Depends(user)):
        return service.keep_old(who[0], trip_id)

    @app.post("/trips/{trip_id}/demo-traffic")
    def demo_traffic(trip_id: str, body: DemoTraffic, who=Depends(user)):
        return service.demo_traffic(who[0], trip_id, body.level, body.road, body.road_id)

    @app.websocket("/trips/{trip_id}/events")
    async def events(socket: WebSocket, trip_id: str):
        await socket.accept()
        try:
            # the token comes in the first message, not in the address, so it is not written to access logs
            first = await asyncio.wait_for(socket.receive_json(), timeout=5)
            token = str(first.get("token", ""))
            name = (await run_in_threadpool(service.who, token))[0]
            seen, last, beat = None, None, 0.0
            clock = asyncio.get_running_loop().time
            while True:
                await run_in_threadpool(service.who, token)  # an expired login ends the stream
                await run_in_threadpool(service.sync)
                if service.stamp(trip_id) != seen:
                    seen = service.stamp(trip_id)
                    state = await run_in_threadpool(service.state, name, trip_id)
                    plain = {k: v for k, v in state.items() if k != "revision"}
                    if plain != last:
                        last = plain
                        await socket.send_json(state)
                if clock() - beat > HEARTBEAT_S:  # lets the screen tell a quiet road from a dead connection
                    beat = clock()
                    await socket.send_json({"ping": True})
                try:
                    await asyncio.wait_for(socket.receive_text(), timeout=0.3)  # notices a closed connection
                except TimeoutError:
                    pass
        except (Refused, TimeoutError, ValueError, AttributeError, KeyError):  # KeyError: not a text message
            await socket.close(code=1008)
        except WebSocketDisconnect:
            pass

    @app.post("/reports")
    def report(body: NewReport, response: Response, who=Depends(user)):
        data = body.model_dump()
        data["observed_at"] = data["observed_at"].isoformat() if data["observed_at"] else None
        out = service.report(*who, data)
        response.status_code = 201 if out["status"] == "accepted" else 200
        return out

    @app.get("/reports/roads_at")
    def roads_at(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180),
                 direction: str = Query(default="unknown", pattern="^(N|NE|E|SE|S|SW|W|NW|unknown)$"), who=Depends(user)):
        return service.roads_at(lat, lon, direction)

    @app.get("/reports/reader")
    def reader(who=Depends(user)):
        return service.reader_status()

    @app.post("/reports/read")
    def read_report(body: TypedReport, who=Depends(user)):
        return service.read_report(*who, body.text, body.lat, body.lon)

    @app.get("/incidents")
    def incidents(who=Depends(decider), full: bool = False):
        return {"incidents": service.list_incidents(full)}

    @app.get("/incidents/{incident_id}")
    def incident(incident_id: str, who=Depends(decider)):
        with service.lock:
            return service.show(service.find(incident_id), full=True)

    @app.post("/incidents/{incident_id}/status")
    def status(incident_id: str, body: Decision, who=Depends(user)):
        return service.decide(*who, incident_id, body.action, body.reason, body.expected_version,
                              body.road, body.direction)

    @app.get("/gates")
    def gates(q: str = Query(default="", max_length=80), who=Depends(decider)):
        return {"gates": service.list_gates(q)}

    @app.post("/gates/{gate_id}/status")
    def gate_status(gate_id: str, body: GateMark, who=Depends(user)):
        return service.mark_gate(*who, gate_id, body.state, body.reason, body.expected_version)

    @app.get("/hospitals")
    def hospitals(who=Depends(user), lat: float | None = Query(None, ge=-90, le=90), lon: float | None = Query(None, ge=-180, le=180)):
        return service.hospitals(None if lat is None or lon is None else (lat, lon))

    @app.get("/ops/trips")
    def ambulances(who=Depends(user)):
        return service.ambulances(who[1])

    if extra:
        extra(app, user)
    return app
