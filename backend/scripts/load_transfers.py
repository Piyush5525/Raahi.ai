"""20 SIMULATED transfers at the same time against the real server and the real map, with every user connected.

    .venv\\Scripts\\python.exe backend\\scripts\\load_transfers.py [--cases 20] [--seconds 60]

The server runs as a program of its own on an empty temporary database, with one FICTIONAL ambulance and driver for each
case. Every screen does what the handoff asks for: it listens live, and loads what changed again. Every
driver sends a position every 3 seconds. All cases are critical, so all have alerts for the authority: the heaviest kind.
All programs run on this one computer, so a separate server has it easier, and real phone networks are slower.
Writes backend/results/load/transfers.md.
"""
import argparse
import json
import math
import os
import re
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
sys.stdout.reconfigure(encoding="utf-8")
TARGETS = {"normal (median)": 0.3, "95 of 100 faster than": 1.0, "slowest": 3.0}  # seconds; ASSUMPTIONS, see other/docs/backend_test_plan.md
HOSPITALS = {"receiver": "demo-south", "receiver2": "demo-east", "receiver3": "demo-southeast"}
STEPS = ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way", "reached_hospital", "handover_done")
DRIVE_MS = 11  # metres a second, 40 km/h


def serve(args):
    """The server's own process. The passwords come through the environment; .env is neither read nor changed for them."""
    import uvicorn

    import api_run

    os.environ["RAAHI_AI"] = "off"
    passwords = json.loads(os.environ.pop("LOAD_PASSWORDS"))
    real = api_run.read_yaml

    def read_yaml(name):
        data = real(name)
        if name == "demo_transfer.yaml":
            first = data["ambulances"][0]
            data["ambulances"] = [{**first, "id": f"LOAD-{n:02}", "driver": f"load{n}", "driver_name": f"Load {n} (fictional)",
                                    "lat": 28.565 + 0.006 * (n % 5), "lon": 77.200 + 0.01 * (n // 5)} for n in range(args.cases)]
        return data

    api_run.read_yaml, api_run.demo_passwords = read_yaml, lambda: passwords
    api_run.ACCOUNTS = {**api_run.ACCOUNTS, **{f"load{n}": "driver" for n in range(args.cases)}}
    app, _ = api_run.build(Path(args.db))
    uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning")).run()


class Load:
    def __init__(self, base, passwords):
        import httpx

        self.base, self.lock = base, threading.Lock()
        self.http = httpx.Client(base_url=base, timeout=30, limits=httpx.Limits(max_connections=200, max_keepalive_connections=200))
        self.times, self.bad, self.late, self.sent, self.heard = defaultdict(list), [], [], {}, defaultdict(list)
        self.stop, self.lost = threading.Event(), []
        self.tokens = {u: self.http.post("/api/login", json={"username": u, "password": p}).json()["token"] for u, p in passwords.items()}

    def call(self, user, method, path, body=None):
        begun = time.perf_counter()
        try:
            reply = self.http.request(method, path, json=body, headers={"Authorization": f"Bearer {self.tokens[user]}"})
            code, answer = reply.status_code, reply.json()
        except Exception as error:
            code, answer = type(error).__name__, {}
        took = time.perf_counter() - begun
        name = f"{method} " + re.sub(r"/(cases|alerts)/[^/]+", r"/\1/{id}", path).split("?")[0]
        with self.lock:
            self.times[name].append(took)
            if code not in (200, 201):
                self.bad.append(f"{code} {name} as {user}")
        return answer

    def listen(self, user, ready):
        """One screen: live updates, and every case or emergency that changed is loaded again, once if several events came together."""
        from websockets.sync.client import connect

        changed, news = {}, threading.Event()

        def reload():
            while not self.stop.is_set():
                if news.wait(0.5):
                    news.clear()
                    while changed:
                        self.call(user, "GET", changed.pop(next(iter(changed))))

        threading.Thread(target=reload, daemon=True).start()
        try:
            with connect(self.base.replace("http", "ws") + "/api/live") as ws:
                ws.send(json.dumps({"token": self.tokens[user]}))
                ws.recv()
                ready.wait(30)
                while not self.stop.is_set():
                    try:
                        e = json.loads(ws.recv(timeout=0.5))
                    except TimeoutError:
                        continue
                    now = time.perf_counter()
                    if "id" not in e:
                        continue
                    with self.lock:
                        self.heard[user].append(e["id"])
                        begun = self.sent.get((e.get("case_id"), e["data"].get("step"))) if e["type"] == "step_done" else None
                        if begun:
                            self.late.append(now - begun)
                    if e.get("case_id"):
                        changed[e["case_id"]] = f"/api/cases/{e['case_id']}"
                    elif e["data"].get("alert_id"):
                        changed[e["data"]["alert_id"]] = f"/api/alerts/{e['data']['alert_id']}"
                    news.set()
        except Exception as error:
            if not self.stop.is_set():
                self.lost.append(f"{user}: {type(error).__name__}")


def road(metres):
    """(lat, lon) this far along the real roads of backend/scripts/run_workflow.py, there and back again."""
    from arrival import metres as between
    from run_workflow import ROAD

    parts = [between(a, b) for a, b in zip(ROAD, ROAD[1:])]
    left = metres % (2 * sum(parts))
    left = min(left, 2 * sum(parts) - left)
    for (a, b), part in zip(zip(ROAD, ROAD[1:]), parts):
        if left <= part:
            return tuple(round(x + (y - x) * left / part, 6) for x, y in zip(a, b))
        left -= part
    return ROAD[-1]


def one_case(load, n, seconds, gate):
    """The whole transfer number n, all of them starting at the same moment."""
    sender, driver, receiver = ("sender", "sender2")[n % 2], f"load{n}", list(HOSPITALS)[n % 3]
    gate.wait()
    made = load.call(sender, "POST", "/api/cases", {
        "priority": "critical", "reason": f"SIMULATED load test {n}", "needs": ["icu_bed", "oxygen"], "age_group": "adult", "ambulance_type": "advanced",
        "receiving_hospital": HOSPITALS[receiver], "contact_person": "Casualty desk", "staff_confirmed": True, "request_id": f"load-test-{n:04}"})
    case = made["id"]
    path = f"/api/cases/{case}"
    load.call(receiver, "POST", path + "/answer", {"answer": "accepted"})
    load.call("dispatcher", "GET", path + "/ambulances")
    load.call("dispatcher", "POST", path + "/assign", {"ambulance_id": f"LOAD-{n:02}"})

    def step(name):
        load.sent[case, name] = time.perf_counter()
        load.call(driver, "POST", path + "/steps", {"step": name})

    for name in STEPS[:4]:
        step(name)
        time.sleep(1)
    load.call("authority", "GET", "/api/alerts")
    alert = next(a["id"] for a in load.call("authority", "GET", "/api/alerts")["alerts"] if a["ambulance"] == f"LOAD-{n:02}")
    load.call("authority", "POST", f"/api/alerts/{alert}/action", {"action": "approve_public"})
    step("on_the_way")
    begun = time.monotonic()
    for turn in range(math.ceil(seconds / 3)):
        lat, lon = road(turn * 3 * DRIVE_MS)
        load.call(driver, "POST", path + "/position", {"lat": lat, "lon": lon, "seq": turn + 1, "age_s": 0.2})
        if turn in (3, 6):
            load.call(receiver, "POST", path + f"/checklist/{('icu_bed', 'oxygen')[turn // 6]}", {"status": "ready"})
        load.call("dispatcher", "GET", "/api/cases?status=open") if turn % 4 == n % 4 else None
        time.sleep(max(0, begun + (turn + 1) * 3 - time.monotonic()))
    step("reached_hospital")
    step("handover_done")
    load.call(receiver, "POST", path + "/received")
    line = load.call(sender, "GET", path + "/timeline")
    return [s["step"] for s in line["steps"]], load.call(sender, "GET", path)["status"]


def spread(times):
    ordered = sorted(times)
    return statistics.median(ordered), ordered[min(len(ordered) - 1, math.ceil(len(ordered) * 0.95) - 1)], ordered[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=60, help="how long the ambulances drive")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--db", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.serve:
        return serve(args)
    import httpx

    import api_run

    everybody = [*api_run.ACCOUNTS, *(f"load{n}" for n in range(args.cases))]
    passwords = {u: secrets.token_urlsafe(12) for u in everybody}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        with (Path(folder) / "server.log").open("w+", encoding="utf-8") as log:
            server = subprocess.Popen([sys.executable, __file__, "--serve", "--cases", str(args.cases), "--port", str(port), "--db", str(Path(folder) / "load.db")],
                                      stdout=log, stderr=log, env={**os.environ, "LOAD_PASSWORDS": json.dumps(passwords), "PYTHONIOENCODING": "utf-8"})
            try:
                begun = time.monotonic()
                while True:  # a refused connection only means that the map is still loading
                    if server.poll() is not None or time.monotonic() - begun > 120:
                        log.seek(0)
                        raise SystemExit("the server did not start:\n" + log.read()[-2000:])
                    try:
                        httpx.get(f"http://127.0.0.1:{port}/api/me", timeout=2)
                        break
                    except httpx.TransportError:
                        time.sleep(0.5)
                screens = ["sender", "sender2", "dispatcher", "authority", *HOSPITALS, *(f"load{n}" for n in range(args.cases))]
                load = Load(f"http://127.0.0.1:{port}", {u: passwords[u] for u in screens})
                ready = threading.Barrier(len(screens) + 1)
                listeners = [threading.Thread(target=load.listen, args=(u, ready), daemon=True) for u in screens]
                [t.start() for t in listeners]
                ready.wait(30)
                print(f"{len(screens)} screens connected; {args.cases} transfers start now", flush=True)
                gate = threading.Barrier(args.cases)
                with ThreadPoolExecutor(args.cases) as pool:
                    done = list(pool.map(lambda n: one_case(load, n, args.seconds, gate), range(args.cases)))
                time.sleep(2)
                load.stop.set()
                [t.join(5) for t in listeners]
                missing = {}
                for user in screens:  # everything kept for this user must also have come live, once
                    kept, after = [], 0
                    while found := load.call(user, "GET", f"/api/events?after={after}").get("events"):
                        kept, after = kept + [e["id"] for e in found], found[-1]["id"]
                    heard = load.heard[user]
                    if set(kept) - set(heard) or len(heard) != len(set(heard)) or heard != sorted(heard):
                        missing[user] = len(set(kept) - set(heard))
                log.flush()
                log.seek(0)
                said = log.read()
                import psutil

                family = [psutil.Process(server.pid), *psutil.Process(server.pid).children(recursive=True)]
                load.cpu = sum(sum(p.cpu_times()[:2]) for p in family)
            finally:
                server.terminate()
                server.wait(10)
    report(args, load, done, missing, said, len(screens))


def report(args, load, done, missing, said, screens):
    every = [t for ts in load.times.values() for t in ts]
    middle, most, slowest = spread(every)
    live = spread(load.late)
    whole = sum([s for s in steps if s in STEPS] == list(STEPS) for steps, _ in done)
    print(f"server used {load.cpu:.0f} s of processor time, the map included")
    checks = {
        "no call failed": not load.bad, "every case has the 7 driver steps once, in order": whole == args.cases, "every case is closed": all(s == "closed" for _, s in done),
        "no live connection was lost": not load.lost, "every event came live, once and in order": not missing, "the server reported no error": not said.strip(),
        **{f"{name} under {limit} s": value <= limit for (name, limit), value in zip(TARGETS.items(), (middle, most, slowest))}}
    out = [f"# Load: {args.cases} SIMULATED transfers at the same time", "",
           f"{screens} screens connected live, {len(every)} calls, positions every 3 s for {args.seconds} s, real server and real road map, everything on this one computer. "
           "The limits are our own ASSUMPTIONS. Not a measurement of a real network or of real phones. "
           "This is ONE run; the slowest answer differs a lot between runs: see other/docs/backend_test_plan.md.", "",
           "| | seconds |", "|---|---|", f"| normal answer (median) | {middle:.3f} |", f"| 95 of 100 answers are faster than | {most:.3f} |", f"| slowest answer | {slowest:.3f} |",
           f"| a driver's tap is on another screen after (median) | {live[0]:.3f} |", f"| ... slowest | {live[2]:.3f} |", "",
           "| call | number | median | 95% | slowest |", "|---|---|---|---|---|"]
    out += [f"| `{name}` | {len(ts)} | " + " | ".join(f"{t:.3f}" for t in spread(ts)) + " |" for name, ts in sorted(load.times.items(), key=lambda i: -max(i[1]))]
    out += ["", "## Checks", "", *(f"- {'ok' if good else 'FAILED'}: {name}" for name, good in checks.items()), ""]
    for title, found in (("Failed calls", Counter(load.bad)), ("Lost connections", load.lost), ("Missing live events", missing), ("Server output", said.strip()[-1500:])):
        if found:
            out += [f"{title}: {found}", ""]
    folder = ROOT / "results" / "load"
    folder.mkdir(parents=True, exist_ok=True)
    text = "\n".join(out)
    (folder / "transfers.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    sys.exit(not all(checks.values()))


if __name__ == "__main__":
    main()
