"""How fast the server answers with 20 SIMULATED trips at once on the pilot map.

    .venv\\Scripts\\python.exe backend\\src\\load_check.py      # -> backend/results/app/load_report.md

Each trip posts its position once a second and listens for events. Halfway, an operator closes a road on the first
trip's route. Uses a temporary database and made-up accounts; nothing is kept.
"""
import json
import os
import platform
import socket
import statistics
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import uvicorn
from websockets.sync.client import connect

from api_run import PilotEnvironment, web_app
from api_service import Service
from api_store import Store

ROOT = Path(__file__).resolve().parent.parent
TRIPS, SECONDS, WORD = 20, 60, "load-check-only"
STARTS = [(28.5995, 77.2190), (28.5355, 77.2090), (28.5665, 77.1790), (28.5700, 77.2400)]  # backend/config/demo.yaml


def spread(times):
    times = sorted(times)
    return (f"{statistics.median(times) * 1000:.0f} ms median, {times[int(len(times) * 0.95)] * 1000:.0f} ms at the "
            f"95th percentile, {times[-1] * 1000:.0f} ms worst ({len(times)} calls)")


def main():
    env = PilotEnvironment(datetime.now(timezone.utc))
    folder = tempfile.TemporaryDirectory(dir=ROOT / "data", ignore_cleanup_errors=True)
    service = Service(env, Store(Path(folder.name) / "load.db"))
    for n in range(TRIPS):
        service.create_user(f"d{n}", WORD, "driver")
    service.create_user("op", WORD, "operator")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(web_app(service, env), host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    base = f"http://127.0.0.1:{port}"

    def client(name):
        c = httpx.Client(base_url=base, timeout=60)
        token = c.post("/login", json={"username": name, "password": WORD}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        return c, token

    starts, locations, events, errors, trips = [], [], {}, [], []
    hospitals = service.hospitals()["hospitals"]
    for n in range(TRIPS):
        c, token = client(f"d{n}")
        lat, lon = STARTS[n % len(STARTS)]
        for goal in hospitals[n * 7 % len(hospitals):] + hospitals:  # the next hospital with a route from here
            began = time.perf_counter()
            made = c.post("/trips", json={"origin": {"lat": lat, "lon": lon},
                                          "destination": {"lat": goal["lat"], "lon": goal["lon"]}}).json()
            if made.get("route") and made["route"]["metres"] > 1000:
                starts.append(time.perf_counter() - began)
                trips.append((n, c, token, made))
                break
    stop = threading.Event()

    def listen(n, token, trip_id):
        with connect(f"ws://127.0.0.1:{port}/trips/{trip_id}/events") as ws:
            ws.send(json.dumps({"token": token}))
            while not stop.is_set():
                try:
                    message = json.loads(ws.recv(timeout=1))
                except TimeoutError:
                    continue
                if "closed" in message and message["closed"]:
                    events.setdefault(n, time.perf_counter())

    def drive(n, c, trip):
        path = trip["route"]["coords"]
        for seq in range(1, SECONDS + 1):
            began = time.perf_counter()
            lat, lon = path[min(seq // 8, len(path) - 1)]
            reply = c.post(f"/trips/{trip['id']}/location", json={"seq": seq, "lat": lat, "lon": lon})
            locations.append(time.perf_counter() - began)
            if reply.status_code != 200:
                errors.append(reply.status_code)
            time.sleep(max(0, 1 - (time.perf_counter() - began)))

    listeners = [threading.Thread(target=listen, args=(n, token, t["id"]), daemon=True) for n, _, token, t in trips]
    drivers = [threading.Thread(target=drive, args=(n, c, t), daemon=True) for n, c, _, t in trips]
    for thread in listeners + drivers:
        thread.start()
    time.sleep(SECONDS / 2)
    path = trips[0][3]["route"]["coords"]
    lat, lon = path[len(path) * 2 // 3]
    reporter, _ = client("d1")
    incident = reporter.post("/reports", json={"lat": lat, "lon": lon, "type": "accident", "passability": "closed",
                                               "direction": "unknown", "stopped_or_passenger": True}).json()
    operator, _ = client("op")
    version = operator.get(f"/incidents/{incident['incident_id']}").json()["version"]
    published = time.perf_counter()
    reply = operator.post(f"/incidents/{incident['incident_id']}/status",
                          json={"action": "closed", "reason": "SIMULATED", "expected_version": version})
    decided = time.perf_counter() - published
    for thread in drivers:
        thread.join()
    stop.set()
    for thread in listeners:
        thread.join(5)
    server.should_exit = True

    waits = [t - published for t in events.values()]
    lines = [
        "# Speed with SIMULATED trips", "",
        f"{len(trips)} trips at once on the pilot map, each posting its position once a second for {SECONDS} s and "
        f"listening for events. Server and clients on one computer ({platform.system()}, {os.cpu_count()} logical "
        "processors), so these figures include the cost of the clients. Run on "
        f"{datetime.now(timezone.utc):%d %b %Y}.", "",
        f"- start a trip (one at a time): {spread(starts)}",
        f"- position update: {spread(locations)}",
        f"- position updates refused or failed: {len(errors)}",
        f"- operator's close: status {reply.status_code}, answered in {decided * 1000:.0f} ms",
        f"- trips that received the closure as an event: {len(events)} of {len(trips)}; "
        f"after publishing: {spread(waits) if waits else 'none'}"]
    out = ROOT / "results" / "app" / "load_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
