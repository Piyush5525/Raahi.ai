"""Record Delhi bus positions near AIIMS from the official GTFS-RT feed. Runs in this window, not as a service.

    python src/bus_recorder.py start [--minutes 10]   # Ctrl+C twice, or `stop` from another window, ends it
    python src/bus_recorder.py stop
    python src/bus_recorder.py status
    python src/bus_recorder.py repair                 # makes a damaged status file again from recorder.log
    python src/bus_recorder.py test-request           # ONE request; prints counts and fields, saves nothing

Data: Delhi Transport Stack (https://delhi.transportstack.in). The key is DELHI_GTFS_RT_KEY in .env and is
never printed, logged or put in a URL.
"""
import argparse
import hashlib
import hmac
import json
import math
import os
import secrets
import shutil
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests
import yaml
from google.transit import gtfs_realtime_pb2

ROOT = Path(__file__).resolve().parent.parent
ENV, LIVE = ROOT / ".env", ROOT / "data" / "delhi_bus" / "live"
ROLLING_S = 20 * 60  # recent.pq (parquet): what live bus speeds are worked out from (src/live_bus.py)
CONFIRM_S = 5  # a second Ctrl+C within this many seconds stops the recorder
KEY_NAME, SALT_NAME = "DELHI_GTFS_RT_KEY", "BUS_ID_SALT"
SCHEMA = pa.schema([("bus", pa.string()), ("route_id", pa.string()), ("trip_id", pa.string()),
                    ("lat", pa.float64()), ("lon", pa.float64()), ("speed_mps", pa.float32()),
                    ("bearing", pa.float32()), ("position_time", pa.timestamp("s", tz="UTC")),
                    ("fetched_time", pa.timestamp("s", tz="UTC"))])


class FetchError(Exception):
    """Carries only a status code or an error class name: never a URL, header or message from the request."""

    def __init__(self, what, status=None, retry_after=None):
        super().__init__(what)
        self.status, self.retry_after = status, retry_after


def read_env(path=ENV):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.strip().removeprefix("export ").partition("=")
            if sep and not name.startswith("#"):
                values[name.strip()] = value.strip().strip("\"'")
    return values


def salt(path=ENV):
    """The secret mixed into bus IDs. Made once and kept in .env."""
    existing = read_env(path).get(SALT_NAME)
    if existing:
        return existing
    new = secrets.token_hex(32)
    before = path.read_bytes() if path.exists() else b""
    with open(path, "ab") as f:
        f.write((b"" if not before or before.endswith(b"\n") else b"\n") + f"{SALT_NAME}={new}\n".encode())
    return new


def http_fetch(config, key, get=requests.get):
    """The feed bytes. A redirect is followed WITHOUT the key, so it cannot leak to another host."""
    try:
        response = get(config["url"], params=config["params"], headers={config["key_header"]: key},
                       timeout=config["timeout_s"], allow_redirects=False)
        if 300 <= response.status_code < 400:
            response = get(response.headers["Location"], timeout=config["timeout_s"])
    except Exception as error:  # the message may hold request details, so only the class name is kept
        raise FetchError(type(error).__name__) from None
    if response.status_code != 200:
        retry = response.headers.get("Retry-After", "")
        raise FetchError(f"HTTP {response.status_code}", response.status_code, int(retry) if retry.isdigit() else None)
    return response.content


def parse_feed(content):
    """(feed timestamp, [position dicts with the raw vehicle id])."""
    feed = gtfs_realtime_pb2.FeedMessage()
    try:
        feed.ParseFromString(content)
        assert feed.header.gtfs_realtime_version
    except Exception:
        raise FetchError("reply is not a GTFS-RT feed") from None
    out = []
    for entity in feed.entity:
        if not entity.HasField("vehicle") or not entity.vehicle.HasField("position"):
            continue
        v, p = entity.vehicle, entity.vehicle.position
        out.append({"vehicle": v.vehicle.id or entity.id, "route_id": v.trip.route_id, "trip_id": v.trip.trip_id,
                    "lat": p.latitude, "lon": p.longitude, "speed_mps": p.speed if p.HasField("speed") else None,
                    "bearing": p.bearing if p.HasField("bearing") else None, "position_time": v.timestamp or None})
    return feed.header.timestamp or None, out


def metres(lat1, lon1, lat2, lon2):
    north = (lat2 - lat1) * 111_320
    east = (lon2 - lon1) * 111_320 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(north, east)


def utc(seconds):
    return None if seconds is None else datetime.fromtimestamp(int(seconds), timezone.utc)


def to_disk(temporary, path, tries=5):
    """Puts a finished file in the place of the old one. First its contents are really written to the disk: without that,
    a power cut can leave the new name with empty contents, which is what happened on 24 December 2026."""
    with open(temporary, "rb+") as f:
        os.fsync(f.fileno())
    for left in range(tries - 1, -1, -1):
        try:
            return temporary.replace(path)
        except PermissionError:  # Windows: another program is reading the old file at this moment
            if not left:
                raise
            time.sleep(0.05)


def write_json(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    to_disk(temporary, path)


def from_log(folder):
    """The status as recorder.log tells it, for when the status file is lost. {} if the log says nothing. Counts are of
    the last start, as in the status file; what the log does not hold (repeats, outside) is 0."""
    try:
        lines = (Path(folder) / "recorder.log").read_bytes().splitlines()
    except OSError:
        return {}
    out = {}
    for line in lines:
        try:
            entry = json.loads(line)
            at, what = datetime.fromisoformat(entry["time"]).timestamp(), entry["what"]
        except (ValueError, KeyError, TypeError):  # half a line after a power cut
            continue
        if what == "start":
            out = {"last_ok": out.get("last_ok"), "stopped_because": "",
                   **dict.fromkeys(("requests", "good", "errors", "rows", "repeats", "outside", "gaps", "ids_blanked"), 0)}
        if not out:
            continue
        out["heartbeat"] = at
        if what == "poll":
            out.update(last_ok=at, requests=out["requests"] + 1, good=out["good"] + 1, rows=out["rows"] + entry.get("saved", 0),
                       hour=utc(at).strftime("%Y%m%dT%HZ"))
        elif what == "error":
            out.update(requests=out["requests"] + 1, errors=out["errors"] + 1)
        elif what == "gap":
            out["gaps"] += 1
        elif what == "stop":
            out["stopped_because"] = entry.get("reason", "")
    if out:
        out.update(running=False, pid=None, hour=out.get("hour"), from_log=True,
                   stopped_because=out["stopped_because"] or "it was cut off (a power cut or a crash)")
    return out


def repair(folder=LIVE):
    """Makes a damaged status file again from the log. The damaged one is kept beside it. No recorded data is touched."""
    path = Path(folder) / "status.json"
    if not path.exists() or read_state(path):
        return "the status file is fine: nothing to repair" if path.exists() else "there is no status file to repair"
    found = from_log(folder)
    if not found:
        return "the status file is damaged and the log does not help; the next start writes a new one"
    kept = path.with_name(f"status.damaged-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json")
    shutil.copy2(path, kept)
    write_json(path, found)
    return f"the status file was made again from recorder.log; the damaged one is kept as {kept.name}"


def read_state(path):
    """The last status written; {} if there is none or it cannot be read."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


class Recorder:
    def __init__(self, pilot, folder, salt_value, fetch, now=time.time, sleep=time.sleep,
                 free_gb=lambda folder: shutil.disk_usage(folder).free / 1e9):
        self.config, self.centre, self.radius = pilot["recorder"], pilot["centre"], pilot["radius_m"]
        self.folder, self.salt, self.fetch = Path(folder), salt_value.encode(), fetch
        self.now, self.sleep, self.free_gb = now, sleep, free_gb
        self.folder.mkdir(parents=True, exist_ok=True)
        self.state_path, self.stop_path = self.folder / "status.json", self.folder / "STOP"
        self.last_seen = {}  # bus -> what identifies its last saved position
        self.hour, self.rows = None, []
        self.recent = []  # the rows of the last ROLLING_S seconds
        previous = read_state(self.state_path) or from_log(self.folder)
        self.last_ok = previous.get("last_ok")
        self.stats = {"requests": 0, "good": 0, "errors": 0, "rows": 0, "repeats": 0, "outside": 0, "gaps": 0, "ids_blanked": 0}
        for path in sorted(self.folder.glob("buses_*.parquet"))[-2:]:  # so a restart does not save repeats
            for row in pq.read_table(path).to_pylist():
                self.last_seen[row["bus"]] = self._identity(row["position_time"], row["lat"], row["lon"])
                if row["fetched_time"].timestamp() >= self.now() - ROLLING_S:
                    self.recent.append(row)

    def hashed(self, vehicle):
        return hmac.new(self.salt, vehicle.encode(), hashlib.sha256).hexdigest()[:16]

    @staticmethod
    def _identity(position_time, lat, lon):
        """The same GPS fix: the same time, or the same place when the feed gives no time."""
        return int(position_time.timestamp()) if position_time else (round(lat, 6), round(lon, 6))

    def log(self, what, **details):
        with open(self.folder / "recorder.log", "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": utc(self.now()).isoformat(), "what": what, **details}) + "\n")

    def keep(self, positions, fetched):
        """New rows within the pilot circle."""
        out = []
        for p in positions:
            if not p["vehicle"] or metres(self.centre["lat"], self.centre["lon"], p["lat"], p["lon"]) > self.radius:
                self.stats["outside"] += 1
                continue
            bus, when = self.hashed(p["vehicle"]), utc(p["position_time"])
            identity = self._identity(when, p["lat"], p["lon"])
            if self.last_seen.get(bus) == identity:
                self.stats["repeats"] += 1
                continue
            self.last_seen[bus] = identity
            row = {k: p[k] for k in ("route_id", "trip_id", "lat", "lon", "speed_mps", "bearing")}
            for field in ("route_id", "trip_id"):  # an ID hidden inside another field would undo the hashing
                if len(p["vehicle"]) >= 4 and p["vehicle"].lower() in row[field].lower():
                    row[field] = None
                    self.stats["ids_blanked"] += 1
            out.append({"bus": bus, "position_time": when, "fetched_time": utc(fetched), **row})
        return out

    def save(self, rows, fetched):
        """One compressed file per UTC hour, rewritten whole so that a crash never leaves half a file."""
        hour = utc(fetched).strftime("%Y%m%dT%HZ")
        path = self.folder / f"buses_{hour}.parquet"
        if hour != self.hour:
            self.hour, self.rows = hour, pq.read_table(path).to_pylist() if path.exists() else []
        if not rows:
            return
        self.rows += rows
        temporary = path.with_suffix(".tmp")
        pq.write_table(pa.Table.from_pylist(self.rows, schema=SCHEMA), temporary, compression="zstd")
        to_disk(temporary, path)

    def roll(self, rows, fetched):
        """A small file of the newest rows, so that the app need not touch the hourly files. A failure here
        (the app may be reading it) is logged and never stops the recording."""
        self.recent = [r for r in self.recent + rows if r["fetched_time"].timestamp() >= fetched - ROLLING_S]
        try:
            temporary = self.folder / "recent.pq.tmp"
            pq.write_table(pa.Table.from_pylist(self.recent, schema=SCHEMA), temporary, compression="zstd")
            temporary.replace(self.folder / "recent.pq")
        except OSError as error:
            self.log("rolling file not written", error=type(error).__name__)

    def poll(self):
        """One request. Returns (feed time, positions) or raises FetchError."""
        self.stats["requests"] += 1
        feed_time, positions = parse_feed(self.fetch())
        fetched = self.now()
        if self.last_ok and fetched - self.last_ok > self.config["gap_after_s"]:
            self.stats["gaps"] += 1
            self.log("gap", seconds=round(fetched - self.last_ok))
        rows = self.keep(positions, fetched)
        self.save(rows, fetched)
        self.roll(rows, fetched)
        self.stats["good"] += 1
        self.stats["rows"] += len(rows)
        self.last_ok = fetched
        self.log("poll", buses_in_feed=len(positions), saved=len(rows))
        return feed_time, positions

    def write_state(self, running, reason=""):
        """The status is for people and for the app to look at: if it cannot be written just now, recording goes on."""
        try:
            self._write_state(running, reason)
        except OSError as error:
            self.log("status not written", error=type(error).__name__)

    def _write_state(self, running, reason):
        write_json(self.state_path, {"running": running, "stopped_because": reason, "heartbeat": self.now(),
                                     "pid": os.getpid(), "last_ok": self.last_ok, "hour": self.hour, **self.stats})

    def run(self, seconds=None):
        """Poll until stopped. Returns why it ended."""
        self.stop_path.unlink(missing_ok=True)
        start, failures, reason = self.now(), 0, ""
        self.log("start")
        pressed = [-math.inf]

        def interrupted(signum, frame):  # one Ctrl+C is often meant for something else, such as copying text
            if self.now() - pressed[0] <= CONFIRM_S:
                raise KeyboardInterrupt
            pressed[0] = self.now()
            self.log("one Ctrl+C ignored")
            print(f"press Ctrl+C again within {CONFIRM_S} seconds to stop", flush=True)

        try:
            previous = signal.signal(signal.SIGINT, interrupted)
        except ValueError:  # not the main thread: Ctrl+C is not ours to handle
            previous = None
        try:
            while not reason:
                if self.free_gb(self.folder) < self.config["min_free_gb"]:
                    reason = f"free disk space is below {self.config['min_free_gb']} GB"
                    break
                began, delay = self.now(), self.config["poll_s"]
                try:
                    self.poll()
                    failures = 0
                except FetchError as error:
                    self.stats["errors"] += 1
                    failures += 1
                    if error.status in (401, 403):
                        reason = f"the key was refused (HTTP {error.status})"
                        break
                    delay = min(self.config["poll_s"] * 2 ** failures, self.config["backoff_max_s"])
                    delay = max(delay, error.retry_after or 0)
                    self.log("error", error=str(error), retry_in_s=delay)
                due = began + delay
                while not reason:
                    self.write_state(True)
                    if self.stop_path.exists():
                        reason = "stop command"
                    elif seconds is not None and self.now() - start >= seconds:
                        reason = "time limit reached"
                    elif self.now() >= due:
                        break
                    else:
                        self.sleep(min(1.0, due - self.now()))
        except KeyboardInterrupt:
            reason = "Ctrl+C"
        finally:
            if previous is not None:
                signal.signal(signal.SIGINT, previous)
        self.stop_path.unlink(missing_ok=True)
        self.log("stop", reason=reason)
        self.write_state(False, reason)
        return reason


def status(folder=LIVE, now=None):
    path = Path(folder) / "status.json"
    if not path.exists():
        return "never started"
    state = read_state(path)
    if not state:
        return ("stopped: its status file cannot be read\n*** THE RECORDER IS NOT RUNNING: its status file is damaged. "
                "Start it with: python src/bus_recorder.py start ***")
    alive = state["running"] and (now or time.time()) - state["heartbeat"] < 60
    head = "RUNNING" if alive else f"stopped: {state['stopped_because'] or 'it ended without saying why'}"
    last = utc(state["last_ok"]).isoformat() if state["last_ok"] else "none"
    now = now or time.time()
    age = f"{(now - state['last_ok']) / 60:.0f} min ago" if state["last_ok"] else "never"
    if not alive:
        head += (f"\n*** THE RECORDER IS NOT RUNNING: no new bus data is being saved. Last good poll: {age}. "
                 "Start it with: python src/bus_recorder.py start ***")
    elif not state["last_ok"] or now - state["last_ok"] > 300:
        head += f"\n*** NO GOOD POLL since {age}: it is running but saving nothing ***"
    return (f"{head}\nlast good poll (UTC): {last}\nrequests {state['requests']}, good {state['good']}, "
            f"errors {state['errors']}, gaps {state['gaps']}\nrows saved {state['rows']}, repeats skipped "
            f"{state['repeats']}")


def main(argv=None, env=ENV, folder=LIVE):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["start", "stop", "status", "repair", "test-request"])
    parser.add_argument("--minutes", type=float)
    args = parser.parse_args(argv)
    if args.command == "status":
        print(status(folder))
        return 0
    if args.command == "repair":
        print(repair(folder))
        return 0
    if args.command == "stop":
        Path(folder).mkdir(parents=True, exist_ok=True)
        (Path(folder) / "STOP").write_text("stop", encoding="utf-8")
        print("asked the recorder to stop")
        return 0
    key = read_env(env).get(KEY_NAME)
    if not key:
        print("WAITING FOR API KEY")
        return 0
    pilot = yaml.safe_load((ROOT / "config" / "pilot.yaml").read_text(encoding="utf-8"))
    recorder = Recorder(pilot, folder, salt(env), lambda: http_fetch(pilot["recorder"], key))
    if args.command == "test-request":
        try:
            content = recorder.fetch()
            feed_time, positions = parse_feed(content)
        except FetchError as error:
            print(f"test request failed: {error}")
            return 1
        print(describe(content, feed_time, positions, recorder, time.time()))
        return 0
    if status(folder).startswith("RUNNING"):
        print("a recorder is already running here")
        return 1
    if (Path(folder) / "status.json").exists() and not read_state(Path(folder) / "status.json"):
        print(repair(folder))
    print(f"recording to {folder}; stop with Ctrl+C or `python src/bus_recorder.py stop`")
    reason = recorder.run(None if args.minutes is None else args.minutes * 60)
    print(f"ended: {reason}\n{status(folder)}")
    return 0


def describe(content, feed_time, positions, recorder, now):
    """Counts and field coverage of one reply. No IDs or positions."""
    near = [p for p in positions if metres(recorder.centre["lat"], recorder.centre["lon"], p["lat"], p["lon"])
            <= recorder.radius]
    ages = sorted(now - p["position_time"] for p in near if p["position_time"])
    filled = {name: sum(p[name] not in (None, "") for p in positions) for name in positions[0]} if positions else {}
    return "\n".join([
        f"reply: {len(content)} bytes, feed timestamp age {now - feed_time:.0f} s" if feed_time else
        f"reply: {len(content)} bytes, no feed timestamp",
        f"buses in the whole feed: {len(positions)}; within {recorder.radius} m: {len(near)}",
        f"fields filled (of {len(positions)}): {filled}",
        f"age of nearby positions, s: median {ages[len(ages) // 2]:.0f}, oldest {ages[-1]:.0f}" if ages else
        "age of nearby positions: not available",
    ])


if __name__ == "__main__":
    sys.exit(main())
