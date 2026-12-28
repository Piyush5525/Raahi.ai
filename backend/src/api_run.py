"""The backend on the real road map of one city, on 127.0.0.1 only.

    python backend/src/api_run.py                # Gurugram, live operation, records in PostgreSQL: http://127.0.0.1:8000
    python backend/src/api_run.py --demo         # Gurugram with SIMULATED ambulances, beds and patients, in a file of its own. For development
    python backend/src/api_run.py --simulator    # only made-up drives, cut off from everything real (simulator.py): http://127.0.0.1:8100
    python backend/src/api_run.py --city delhi   # the first pilot, 5 km around AIIMS, with its own database
    python backend/src/api_run.py --same-wifi    # also for phones in the same Wi-Fi (same_wifi.py); off unless asked for

Demo accounts (see ACCOUNTS) get random passwords, written once to backend/.env and never
printed. Gurugram needs its road map (v1/roads.py); Delhi needs roads.py, route_map.py fetch and system4.py update.
"""
import argparse
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg
import yaml
from fastapi import Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import bus_recorder
import journeys
import live_api
import live_bus
import same_wifi
import simulator
import ways_api
import workflow_api
from shapely.geometry import LineString, MultiLineString, mapping
from shapely.ops import linemerge

from api_app import create_app
from api_service import Environment, Service
from api_store import Store
from eta_network import ROOT
from hospital_list import curate
from note_reader import NoteReader
from report_reader import LocalModel, Off
from roads import PILOT
from route_map import IST, ROUNDABOUT_NAME, PilotMap
from v1 import api as v1_api
from v1 import settings as v1_settings
from workflow import Workflow
from workflow_store import WorkflowStore

ENV = ROOT / ".env"
DB = ROOT / "data" / "app" / "raahi.db"
FRONT = ROOT.parent / "frontend"
WEB = Path(os.environ.get("RAAHI_WEB_DIST") or FRONT / "web" / "dist")  # the tests build into their own folder
NEW_WEB = None if os.environ.get("RAAHI_WEB_DIST") else FRONT / "apps" / "apps" / "dashboard" / "dist"  # the main screens; the older ones stay beside them
ACCOUNTS = {"driver": "driver", "operator": "operator", "operator2": "operator", "authority": "authority",
            # the patient transfer workflow; which hospital or ambulance each has is in backend/config/demo_transfer.yaml
            "sender": "sending_hospital", "sender2": "sending_hospital", "dispatcher": "ambulance_service",
            "receiver": "receiving_hospital", "receiver2": "receiving_hospital", "receiver3": "receiving_hospital",
            "receiver4": "receiving_hospital", "driver2": "driver", "driver3": "driver", "driver4": "driver"}
SPEED_REFRESH_S = 300
BUS_REFRESH_S = 60
CITIES = {"gurugram": {"db": ROOT / "data" / "app" / "gurugram.db", "demo": "gurugram_transfer.yaml", "accounts": {"receiver5": "receiving_hospital"}},
          "delhi": {"db": DB, "demo": "demo_transfer.yaml", "accounts": {}}}
ATTRIBUTION = "Road map (c) OpenStreetMap contributors, ODbL. Bus speeds: Delhi Transport Stack (Delhi Buses GTFS-RT)."


def demo_passwords(path=ENV, accounts=None):
    """{username: password}. Missing ones are made and appended to .env; other lines are not read or changed."""
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    out, new = {}, []
    for name in accounts or ACCOUNTS:
        key = f"RAAHI_DEMO_PASSWORD_{name.upper()}"
        found = re.search(rf"^{key}=(.+)$", text, re.MULTILINE)
        out[name] = found.group(1).strip() if found else secrets.token_urlsafe(12)
        if not found:
            new.append(f"{key}={out[name]}")
    if new:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(("" if not text or text.endswith("\n") else "\n") + "\n".join(new) + "\n")
    return out


def setting(name, default="", path=ENV):
    """A setting from the environment, else from .env."""
    if name in os.environ:
        return os.environ[name]
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    found = re.search(rf"^{name}=(.*)$", text, re.MULTILINE)
    return found.group(1).strip() if found else default


def read_yaml(name):
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


class PilotEnvironment(Environment):
    city = PILOT["city"]

    def __init__(self, now):
        self.pilot = PilotMap()
        self.bus_until = self.pilot.latest_time().to_pydatetime() if self.pilot.has_bus_data() else None
        self.engine = self.pilot.engine(pd.Timestamp(now))
        self.engine.router.speeds = self.pilot.speeds(pd.Timestamp(now), live=True)
        self.live_buses = {}  # edge -> (Speed, newest bus), kept up to date by watch_buses
        self.speeds_at = now
        self._hospitals = curate(self.pilot.hospitals(self.engine))
        self.info = {"centre": PILOT["centre"], "radius_m": PILOT["radius_m"], "attribution": ATTRIBUTION,
                     "starts": yaml.safe_load((ROOT / "config" / "demo.yaml").read_text(encoding="utf-8"))["starts"],
                     "bus_data_until": (f"{self.pilot.latest_time() + IST:%d %b %Y %H:%M} IST" if self.pilot.has_bus_data()
                                        else "none, all speeds are assumptions")}

    def xy(self, lat, lon):
        return self.pilot.xy(lat, lon)

    def bus_data_until(self):
        """When the recorded bus speeds end, or None if there are none."""
        return self.bus_until

    def landmark(self):
        return "AIIMS", self.engine.centre

    def latlon(self, x, y):
        lon, lat = self.pilot.project(x, y, direction="INVERSE")
        return float(lat), float(lon)

    def hospitals(self):
        return self._hospitals

    def places(self):
        if not hasattr(self, "_places"):
            self._places = self.pilot.landmarks()
        return self._places

    def refresh(self, now):
        """The base speeds, when it is time to work them out again."""
        if (now - self.speeds_at).total_seconds() >= SPEED_REFRESH_S:
            self.speeds_at = now
            return self.pilot.speeds(pd.Timestamp(now), live=True)

    def recent(self):
        return self.live_buses

    def watch_buses(self):
        """Every minute, in a process of its own: bus speeds from the recorder's rolling file."""
        def use(found):
            self.live_buses = found

        live_bus.watch(bus_recorder.LIVE / "recent.pq", use, BUS_REFRESH_S)

    def roads(self):
        """Every road segment once, as GeoJSON, for the screens to draw."""
        groups, seen = {}, set()
        for edge, points in zip(self.pilot.network.edges, self.pilot.lonlat):
            mark = frozenset(points)
            if mark in seen:
                continue
            seen.add(mark)
            name = "" if ROUNDABOUT_NAME.match(edge.name) else edge.name  # not written on the map either
            key = (edge.highway.removesuffix("_link"), name, bool(edge.level))
            groups.setdefault(key, []).append(LineString([(round(x, 6), round(y, 6)) for x, y in points]))
        features = []
        for (kind, name, raised), lines in groups.items():  # joined up, so that a name has room to be written along it
            joined = linemerge(lines) if name else MultiLineString(lines)
            features.append({"type": "Feature", "properties": {"kind": kind, "name": name, "raised": raised},
                             "geometry": mapping(joined)})
        return {"type": "FeatureCollection", "features": features}


class Screens(StaticFiles):
    """Built screens from several folders: a file is taken from the first folder that has it."""

    def __init__(self, folders):
        super().__init__(directory=folders[0], html=True)
        self.all_directories = list(folders)

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        name = path.replace("\\", "/")
        if response.status_code in (200, 304):  # hashed names never change; a page must be asked for again, or an old one stays after an update
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if name.startswith("assets/") else "no-cache"
        return response


def web_app(service, env, roads=None, workflow=None, origins=(), v1=None, live=False, only_simulation=False):
    """The API plus the map data and the built screens. workflow: the patient transfers, if they are served too. v1: the Gurugram part.
    live: no simulation, no guided drives, and only the main screens, because the older ones show demo things."""
    roads = roads or env.roads()

    def extra(app, user):
        from fastapi.middleware.gzip import GZipMiddleware

        app.add_middleware(GZipMiddleware, minimum_size=2000)
        if origins:  # the screens may be served from another local address while they are being built
            from fastapi.middleware.cors import CORSMiddleware

            app.add_middleware(CORSMiddleware, allow_origins=list(origins), allow_methods=["GET", "POST"],
                               allow_headers=["Authorization", "Content-Type"])
        if workflow:
            workflow_api.add(app, workflow, user)
        if v1:
            v1_api.add(app, user, v1)
        if workflow:
            ways_api.add(app, user, workflow, v1)
        if live:
            live_api.add(app, user, workflow, v1)
            journeys.add(app, user, workflow, v1)
            live_api.refuse_demo(app)
        if only_simulation:
            simulator.add(app, NEW_WEB, service)

        @app.get("/map/roads")
        def map_roads(who=Depends(user)):
            return roads

        @app.get("/map/info")
        def map_info(who=Depends(user)):
            return env.info

        folders = [folder for folder in (NEW_WEB, WEB) if folder and (folder / "index.html").exists()]
        app.state.mapbox_page = bool(folders) and folders[0] == NEW_WEB
        app.state.outside = v1.browser_may() if v1 else frozenset()  # nothing, in zero-cost mode
        if live or only_simulation:
            folders = folders[:1]
        elif app.state.mapbox_page and len(folders) > 1:
            @app.get("/classic/", include_in_schema=False)
            def classic():  # the older transfer screens
                return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
        if folders:
            app.mount("/", Screens(folders), name="web")

    return create_app(service, extra)


def frontend_origins():
    found = [o.strip().rstrip("/") for o in setting("RAAHI_FRONTEND_ORIGINS").split(",") if o.strip()]
    if "*" in found:
        raise SystemExit("RAAHI_FRONTEND_ORIGINS must name each address, for example http://localhost:5173")
    return found


def environment(city):
    if city == "gurugram":
        from city_map import GurugramEnvironment

        return GurugramEnvironment()
    return PilotEnvironment(datetime.now(timezone.utc))


def places_only(demo):
    """The hospitals and who works where, without the invented beds, ambulances and patients of the demo."""
    return {"hospitals": [{k: v for k, v in h.items() if k != "can"} for h in demo["hospitals"]], "ambulances": [], "patients": [], "users": demo["users"]}


def records():
    """The address of the PostgreSQL database. Live operation has no second place to fall back to."""
    address = v1_api.settings().database()
    if not address:
        raise SystemExit("Live operation needs its database. Run: backend\\scripts\\dev.ps1 services   (or start with --demo)")
    return address


def build(db=None, rules=None, city="delhi", live=False, only_simulation=False):
    """rules: replaces some of backend/config/workflow.yaml, for backend/scripts/run_workflow.py, which plays its cases in Delhi.
    live: nothing simulated or invented; the records are in PostgreSQL (db: another address, for the tests)."""
    place = CITIES[city]
    db = db or (records() if live else place["db"])
    rules = {**read_yaml("workflow.yaml"), **(rules or {}), **({"demo_mode": False, "operational": True} if live else {})}
    env = environment(city)
    if not live:
        db.parent.mkdir(parents=True, exist_ok=True)
    ai = rules["ai"]  # one model for everything, loaded the first time it is needed
    reader = Off() if setting("RAAHI_AI") == "off" else LocalModel(
        min_gpu_gb=ai["min_free_gpu_gb"], min_ram_gb=ai["min_free_ram_gb"], retry_s=ai["retry_s"])
    service = Service(env, Store(db), reader=reader)
    threading.Thread(target=env.watch_buses, daemon=True).start()
    accounts = {**ACCOUNTS, **place["accounts"]}
    for name, password in (demo_passwords(accounts=accounts) if place["accounts"] else demo_passwords()).items():
        service.create_user(name, password, accounts[name])
    flow = Workflow(service, WorkflowStore(db), rules, places_only(read_yaml(place["demo"])) if live or only_simulation else read_yaml(place["demo"]))
    flow.notes = NoteReader(reader, ai, service.clock)
    first, *_, last = [(h["lat"], h["lon"]) for h in flow.store.hospitals().values()]
    flow.arrivals.between(first, last)  # the first route after a start is ten times slower; no user should wait for it
    threading.Thread(target=flow.run, daemon=True).start()
    # the simulator never asks an outside service, whatever is switched on for the real server
    config = v1_settings.settings().model_copy(update={"zero_cost": True}) if only_simulation else None
    hub = v1_api.Hub(config, mode="live" if live else "simulator" if only_simulation else "demo")
    if live:
        flow.edges = hub.edges
    if hub.config.tomtom_polling and not hub.off("tomtom") and not only_simulation:
        threading.Thread(target=hub.feed.run, args=(v1_api.CFG["tomtom"]["poll_s"], threading.Event()), daemon=True).start()
    return web_app(service, env, workflow=flow, origins=() if only_simulation else frontend_origins(), v1=hub, live=live, only_simulation=only_simulation), service


def serve(app, port, sockets):
    import uvicorn

    print(f"RAAHI simulator, SIMULATION ONLY: http://127.0.0.1:{port}/\n"
          f"  made-up drives on the real road map. Nothing is saved, and no real record can be changed from here\n"
          f"  the same sign-ins as RAAHI. Stop with Ctrl+C.", flush=True)
    uvicorn.Server(uvicorn.Config(app, log_level="warning", ws_max_size=16_384, proxy_headers=False)).run(sockets=sockets)


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=None, help="default: 8000, and 8100 for the simulator")
    parser.add_argument("--simulator", action="store_true", help="only made-up drives, cut off from everything real")
    parser.add_argument("--city", choices=list(CITIES), default=None, help="default: RAAHI_CITY in .env, else gurugram")
    parser.add_argument("--db", default=None, help="default: the database of that city in backend/data/app")
    parser.add_argument("--demo", action="store_true", help="SIMULATED ambulances, beds and patients, for development. Delhi is always a demo")
    parser.add_argument("--same-wifi", action="store_true", help="also answer phones in the same Wi-Fi. Only in a network you trust")
    parser.add_argument("--wifi-address", help="this computer's address in the Wi-Fi, if the wrong one is found")
    args = parser.parse_args()
    args.port = args.port or (simulator.PORT if args.simulator else 8000)
    if args.simulator and (args.demo or args.db or args.same_wifi or args.city == "delhi"):
        raise SystemExit("--simulator stands alone: Gurugram, on this computer only, with a file of its own")
    hosts = ["127.0.0.1"] + ([same_wifi.address(args.wifi_address)] if args.same_wifi else [])
    sockets = same_wifi.listen(hosts, args.port)

    city = args.city or setting("RAAHI_CITY", "gurugram").lower() or "gurugram"
    if city not in CITIES:
        raise SystemExit(f"RAAHI_CITY must be one of: {', '.join(CITIES)}")
    live = city == "gurugram" and not args.demo and not args.simulator
    if args.simulator:
        simulator.read_only()
        return serve(build(ROOT / "data" / "app" / "simulator.db", city="gurugram", only_simulation=True)[0], args.port, sockets)
    try:
        app, _ = build(args.db and (args.db if live else Path(args.db)), city=city, live=live)
    except psycopg.OperationalError:
        raise SystemExit("The database does not answer. Run: backend\\scripts\\dev.ps1 services") from None
    base = f"http://127.0.0.1:{args.port}"
    if live:
        print(f"RAAHI, Gurugram, live operation (prototype, not for real emergencies): {base}/\n"
              f"  one sign-in for every role. Records: PostgreSQL. No simulation runs here\n"
              f"  passwords are in backend\\.env (RAAHI_DEMO_PASSWORD_...). Stop with Ctrl+C.", flush=True)
    else:
        print(f"Raahi.ai ({city}), DEMO with simulated data:{' ' * (8 - len(city))} {base}/          one sign-in for every role\n"
              f"  users: sender, dispatcher, driver, receiver, operator, authority (all in backend/config/{CITIES[city]['demo']})\n"
              f"Transfer API:       {base}/api/      (see frontend/handoff/API.md)\n"
              f"  screens allowed from: {', '.join(frontend_origins()) or 'this address only (RAAHI_FRONTEND_ORIGINS)'}\n"
              f"Older screens:      {base}/classic/ and {base}/drive/ (user: driver)\n"
              f"Operator dashboard: {base}/ops/     (users: operator, operator2, authority)\n"
              f"Gurugram V1:        {base}/gurugram/ (any user; operator checks hospital access. Needs backend/scripts/dev.ps1 services)\n"
              f"Passwords are in backend\\.env (RAAHI_DEMO_PASSWORD_...). Stop with Ctrl+C.", flush=True)
    if city == "delhi":
        recorder = bus_recorder.status().splitlines()
        print("Bus recorder: " + " ".join(line for line in recorder[:2] if not line.startswith("last good")), flush=True)
    if args.same_wifi:
        allowed = frontend_origins()
        app = same_wifi.OnlyOrigins(app, [*allowed, *(f"http://{h}:{args.port}" for h in (*hosts, "localhost"))])
        print(f"SAME WI-FI MODE IS ON: http://{hosts[1]}:{args.port}/api/  Only in a network you trust: this is not encrypted.\n"
              f"  screens on a phone need their address in RAAHI_FRONTEND_ORIGINS, for example http://{hosts[1]}:5173"
              + ("" if any(hosts[1] in o for o in allowed) else "  <- NOT THERE YET, so they will be refused") +
              "\n  Turn it off: Ctrl+C, then start without --same-wifi.", flush=True)
    # proxy_headers off: a caller could write any address there and get round the limit on wrong passwords
    uvicorn.Server(uvicorn.Config(app, log_level="warning", ws_max_size=16_384, proxy_headers=False)).run(sockets=sockets)


if __name__ == "__main__":
    main()
