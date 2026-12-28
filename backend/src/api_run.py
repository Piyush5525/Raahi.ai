"""The backend on the real pilot map, on 127.0.0.1 only.

    python backend/src/api_run.py                # http://127.0.0.1:8000
    python backend/src/api_run.py --same-wifi    # also for phones in the same Wi-Fi (same_wifi.py); off unless asked for

Demo accounts (see ACCOUNTS) get random passwords, written once to backend/.env and never
printed. Needs the map (roads.py, route_map.py fetch) and System 4 results (system4.py update).
"""
import argparse
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml
from fastapi import Depends
from fastapi.staticfiles import StaticFiles

import bus_recorder
import live_bus
import same_wifi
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
from workflow import Workflow
from workflow_store import WorkflowStore

ENV = ROOT / ".env"
DB = ROOT / "data" / "app" / "raahi.db"
WEB = Path(os.environ.get("RAAHI_WEB_DIST") or ROOT.parent / "frontend" / "web" / "dist")  # the tests build into their own folder
ACCOUNTS = {"driver": "driver", "operator": "operator", "operator2": "operator", "authority": "authority",
            # the patient transfer workflow; which hospital or ambulance each has is in backend/config/demo_transfer.yaml
            "sender": "sending_hospital", "sender2": "sending_hospital", "dispatcher": "ambulance_service",
            "receiver": "receiving_hospital", "receiver2": "receiving_hospital", "receiver3": "receiving_hospital",
            "receiver4": "receiving_hospital", "driver2": "driver", "driver3": "driver", "driver4": "driver"}
SPEED_REFRESH_S = 300
BUS_REFRESH_S = 60
ATTRIBUTION = "Road map (c) OpenStreetMap contributors, ODbL. Bus speeds: Delhi Transport Stack (Delhi Buses GTFS-RT)."


def demo_passwords(path=ENV):
    """{username: password}. Missing ones are made and appended to .env; other lines are not read or changed."""
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    out, new = {}, []
    for name in ACCOUNTS:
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


def web_app(service, env, roads=None, workflow=None, origins=(), v1=None):
    """The API plus the map data and the built screens. workflow: the patient transfers, if they are served too. v1: the Gurugram part."""
    roads = roads or env.roads()
    latest = env.pilot.latest_time()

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

        @app.get("/map/roads")
        def map_roads(who=Depends(user)):
            return roads

        @app.get("/map/info")
        def map_info(who=Depends(user)):
            return {"centre": PILOT["centre"], "radius_m": PILOT["radius_m"], "attribution": ATTRIBUTION,
                    "starts": yaml.safe_load((ROOT / "config" / "demo.yaml").read_text(encoding="utf-8"))["starts"],
                    "bus_data_until": (f"{latest + IST:%d %b %Y %H:%M} IST" if env.pilot.has_bus_data()
                                       else "none, all speeds are assumptions")}

        if WEB.exists():
            app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

    return create_app(service, extra)


def frontend_origins():
    found = [o.strip().rstrip("/") for o in setting("RAAHI_FRONTEND_ORIGINS").split(",") if o.strip()]
    if "*" in found:
        raise SystemExit("RAAHI_FRONTEND_ORIGINS must name each address, for example http://localhost:5173")
    return found


def build(db=DB, rules=None):
    """rules: replaces some of backend/config/workflow.yaml, for backend/scripts/run_workflow.py."""
    rules = {**read_yaml("workflow.yaml"), **(rules or {})}
    env = PilotEnvironment(datetime.now(timezone.utc))
    db.parent.mkdir(parents=True, exist_ok=True)
    ai = rules["ai"]  # one model for everything, loaded the first time it is needed
    reader = Off() if setting("RAAHI_AI") == "off" else LocalModel(
        min_gpu_gb=ai["min_free_gpu_gb"], min_ram_gb=ai["min_free_ram_gb"], retry_s=ai["retry_s"])
    service = Service(env, Store(db), reader=reader)
    threading.Thread(target=env.watch_buses, daemon=True).start()
    for name, password in demo_passwords().items():
        service.create_user(name, password, ACCOUNTS[name])
    flow = Workflow(service, WorkflowStore(db), rules, read_yaml("demo_transfer.yaml"))
    flow.notes = NoteReader(reader, ai, service.clock)
    first, *_, last = [(h["lat"], h["lon"]) for h in flow.store.hospitals().values()]
    flow.arrivals.between(first, last)  # the first route after a start is ten times slower; no user should wait for it
    threading.Thread(target=flow.run, daemon=True).start()
    hub = v1_api.Hub()
    if hub.config.tomtom_polling:
        threading.Thread(target=hub.feed.run, args=(v1_api.CFG["tomtom"]["poll_s"], threading.Event()), daemon=True).start()
    return web_app(service, env, workflow=flow, origins=frontend_origins(), v1=hub), service


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=str(DB))
    parser.add_argument("--same-wifi", action="store_true", help="also answer phones in the same Wi-Fi. Only in a network you trust")
    parser.add_argument("--wifi-address", help="this computer's address in the Wi-Fi, if the wrong one is found")
    args = parser.parse_args()
    hosts = ["127.0.0.1"] + ([same_wifi.address(args.wifi_address)] if args.same_wifi else [])
    sockets = same_wifi.listen(hosts, args.port)

    app, _ = build(Path(args.db))
    base = f"http://127.0.0.1:{args.port}"
    print(f"Transfer API:       {base}/api/   (see frontend/handoff/API.md)\n"
          f"  users: sender, dispatcher, driver, receiver, receiver2, authority (all in backend/config/demo_transfer.yaml)\n"
          f"  screens allowed from: {', '.join(frontend_origins()) or 'this address only (RAAHI_FRONTEND_ORIGINS)'}\n"
          f"Driver app:         {base}/drive/   (user: driver)\n"
          f"Operator dashboard: {base}/ops/     (users: operator, operator2, authority)\n"
          f"Gurugram V1:        {base}/gurugram/ (any user; operator checks hospital access. Needs backend/scripts/dev.ps1 services)\n"
          f"Passwords are in backend\\.env (RAAHI_DEMO_PASSWORD_...). Stop with Ctrl+C.", flush=True)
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
