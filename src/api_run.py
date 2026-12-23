"""The backend on the real pilot map, on 127.0.0.1 only.

    python src/api_run.py            # http://127.0.0.1:8000

Demo accounts (driver, operator, operator2, authority) get random passwords, written once to .env and never
printed. Needs the map (roads.py, route_map.py fetch) and System 4 results (system4.py update).
"""
import argparse
import os
import re
import secrets
import threading
from pathlib import Path

import pandas as pd
import yaml
from fastapi import Depends
from fastapi.staticfiles import StaticFiles

import bus_recorder
from shapely.geometry import LineString, MultiLineString, mapping
from shapely.ops import linemerge

from api_app import create_app
from api_service import Environment, Service
from api_store import Store
from eta_network import ROOT
from hospital_list import curate
from report_reader import LocalModel, Off
from route_map import IST, PilotMap

ENV = ROOT / ".env"
DB = ROOT / "data" / "app" / "raahi.db"
WEB = Path(os.environ.get("RAAHI_WEB_DIST") or ROOT / "web" / "dist")  # the tests build into their own folder
ACCOUNTS = {"driver": "driver", "operator": "operator", "operator2": "operator", "authority": "authority"}
SPEED_REFRESH_S = 300
ATTRIBUTION = "Road map (c) OpenStreetMap contributors, ODbL. Bus speeds: Delhi Transport Stack (Delhi Buses GTFS-RT)."


def demo_passwords(path=ENV):
    """{username: password}. Missing ones are made and appended to .env; other lines are not read or changed."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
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


class PilotEnvironment(Environment):
    def __init__(self, now):
        self.pilot = PilotMap()
        self.engine = self.pilot.engine(pd.Timestamp(now))
        self.speeds_at = now
        self._hospitals = curate(self.pilot.hospitals(self.engine))

    def xy(self, lat, lon):
        return self.pilot.xy(lat, lon)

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
        if (now - self.speeds_at).total_seconds() >= SPEED_REFRESH_S:
            router = self.engine.router
            router.speeds = self.pilot.speeds(pd.Timestamp(now))
            router.vmax = max(s.kmh for s in router.speeds) / 3.6
            self.speeds_at = now

    def roads(self):
        """Every road segment once, as GeoJSON, for the screens to draw."""
        groups, seen = {}, set()
        for edge, points in zip(self.pilot.network.edges, self.pilot.lonlat):
            mark = frozenset(points)
            if mark in seen:
                continue
            seen.add(mark)
            key = (edge.highway.removesuffix("_link"), edge.name, bool(edge.level))
            groups.setdefault(key, []).append(LineString([(round(x, 6), round(y, 6)) for x, y in points]))
        features = []
        for (kind, name, raised), lines in groups.items():  # joined up, so that a name has room to be written along it
            joined = linemerge(lines) if name else MultiLineString(lines)
            features.append({"type": "Feature", "properties": {"kind": kind, "name": name, "raised": raised},
                             "geometry": mapping(joined)})
        return {"type": "FeatureCollection", "features": features}


def web_app(service, env, roads=None):
    """The API plus the map data and the built screens."""
    from roads import PILOT

    roads = roads or env.roads()
    latest = env.pilot.latest_time()

    def extra(app, user):
        from fastapi.middleware.gzip import GZipMiddleware

        app.add_middleware(GZipMiddleware, minimum_size=2000)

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


def build(db=DB):
    from datetime import datetime, timezone

    env = PilotEnvironment(datetime.now(timezone.utc))
    db.parent.mkdir(parents=True, exist_ok=True)
    reader = Off() if os.environ.get("RAAHI_AI") == "off" else LocalModel()
    service = Service(env, Store(db), reader=reader)
    threading.Thread(target=reader.load, daemon=True).start()  # loaded once; the screens show it waiting
    for name, password in demo_passwords().items():
        service.create_user(name, password, ACCOUNTS[name])
    return web_app(service, env), service


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=str(DB))
    args = parser.parse_args()

    app, _ = build(Path(args.db))
    base = f"http://127.0.0.1:{args.port}"
    print(f"Driver app:         {base}/drive/   (user: driver)\n"
          f"Operator dashboard: {base}/ops/     (users: operator, operator2, authority)\n"
          f"Passwords are in .env (RAAHI_DEMO_PASSWORD_...). Stop with Ctrl+C.", flush=True)
    recorder = bus_recorder.status().splitlines()
    print("Bus recorder: " + " ".join(line for line in recorder[:2] if not line.startswith("last good")), flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning", ws_max_size=16_384)


if __name__ == "__main__":
    main()
