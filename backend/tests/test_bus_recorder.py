"""Recorder tests. Every feed here is FICTIONAL; nothing goes over the network."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pyarrow.parquet as pq
import pytest
import yaml
from google.transit import gtfs_realtime_pb2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import bus_recorder as br  # noqa: E402

PILOT = yaml.safe_load((br.ROOT / "config" / "pilot.yaml").read_text(encoding="utf-8"))
KEY = "FICTIONAL-KEY-123"
T0 = 1_796_104_800  # 2026-12-01 06:00:00 UTC
NEAR, FAR = (28.5650, 77.2100), (28.7000, 77.1000)


def feed(*buses, stamp=T0):
    """buses: (vehicle id, (lat, lon), position time)."""
    message = gtfs_realtime_pb2.FeedMessage()
    message.header.gtfs_realtime_version, message.header.timestamp = "2.0", stamp
    for number, (vehicle, (lat, lon), when) in enumerate(buses):
        entity = message.entity.add()
        entity.id = str(number)
        entity.vehicle.vehicle.id, entity.vehicle.vehicle.license_plate = vehicle, f"PLATE-{vehicle}"
        entity.vehicle.trip.route_id, entity.vehicle.trip.trip_id = "r1", "t1"
        entity.vehicle.position.latitude, entity.vehicle.position.longitude = lat, lon
        entity.vehicle.timestamp = when
    return message.SerializeToString()


class Clock:
    def __init__(self, start=T0):
        self.t, self.slept = start, []

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.t += seconds


def recorder(folder, replies, clock, free=100.0, pilot=PILOT):
    """replies: feed bytes or exceptions, one per request; the last one repeats."""
    calls = []

    def fetch():
        calls.append(clock.t)
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    r = br.Recorder(pilot, folder, "salt-for-tests", fetch, clock.now, clock.sleep, lambda _: free)
    r.calls = calls
    return r


def rows(folder):
    return [row for path in sorted(folder.glob("buses_*.parquet")) for row in pq.read_table(path).to_pylist()]


def log(folder):
    return [json.loads(line) for line in (folder / "recorder.log").read_text().splitlines()]


def test_keeps_only_nearby_buses_and_hides_their_ids(tmp_path):
    r = recorder(tmp_path, [feed(("DL1PC0001", NEAR, T0), ("DL1PC0002", FAR, T0))], Clock())
    r.poll()
    saved = rows(tmp_path)
    assert len(saved) == 1 and r.stats["outside"] == 1
    assert saved[0]["bus"] == r.hashed("DL1PC0001") and len(saved[0]["bus"]) == 16
    everything = b"".join(p.read_bytes() for p in tmp_path.iterdir())
    assert b"DL1PC0001" not in everything and b"PLATE" not in everything
    other = br.Recorder(PILOT, tmp_path / "x", "another salt", None)
    assert other.hashed("DL1PC0001") != r.hashed("DL1PC0001")


def test_times_are_utc_and_files_are_compressed(tmp_path):
    recorder(tmp_path, [feed(("a", NEAR, T0 - 20))], Clock()).poll()
    path, = tmp_path.glob("buses_*.parquet")
    assert path.name == "buses_20261201T06Z.parquet"
    row, = rows(tmp_path)
    assert str(row["position_time"].tzinfo) == "UTC" and row["position_time"].timestamp() == T0 - 20
    assert row["fetched_time"].timestamp() == T0
    assert pq.ParquetFile(path).metadata.row_group(0).column(0).compression == "ZSTD"


def test_repeated_positions_are_skipped_also_after_a_restart(tmp_path):
    reply = feed(("a", NEAR, T0))
    r = recorder(tmp_path, [reply], Clock())
    r.poll()
    r.poll()
    assert len(rows(tmp_path)) == 1 and r.stats["repeats"] == 1
    again = recorder(tmp_path, [reply, feed(("a", NEAR, T0 + 30))], Clock(T0 + 60))
    again.poll()
    again.poll()
    assert len(rows(tmp_path)) == 2 and again.stats["repeats"] == 1


def test_one_file_per_hour_and_a_restart_adds_to_it(tmp_path):
    recorder(tmp_path, [feed(("a", NEAR, T0))], Clock()).poll()
    recorder(tmp_path, [feed(("b", NEAR, T0))], Clock(T0 + 10)).poll()
    recorder(tmp_path, [feed(("c", NEAR, T0 + 3600))], Clock(T0 + 3600)).poll()
    assert sorted(p.name for p in tmp_path.glob("*.parquet")) == ["buses_20261201T06Z.parquet",
                                                                 "buses_20261201T07Z.parquet"]
    assert len(rows(tmp_path)) == 3


def test_polls_every_30_seconds_and_backs_off_after_errors(tmp_path):
    clock = Clock()
    fail = br.FetchError("ConnectionError")
    r = recorder(tmp_path, [fail, fail, fail, feed(("a", NEAR, T0))], clock)
    assert r.run(seconds=500) == "time limit reached"
    assert [t - T0 for t in r.calls][:6] == [0, 60, 180, 420, 450, 480]
    assert [e["retry_in_s"] for e in log(tmp_path) if e["what"] == "error"] == [60, 120, 240]
    assert [e["seconds"] for e in log(tmp_path) if e["what"] == "gap"] == []  # nothing good before the errors


def test_a_gap_is_logged_after_an_outage_and_after_a_restart(tmp_path):
    good, fail = feed(("a", NEAR, T0)), br.FetchError("Timeout")
    r = recorder(tmp_path, [good, fail, fail, good], Clock())
    r.run(seconds=215)
    assert [e["seconds"] for e in log(tmp_path) if e["what"] == "gap"] == [210]
    again = recorder(tmp_path, [good], Clock(T0 + 1000))
    again.poll()
    assert again.stats["gaps"] == 1


def test_retry_after_is_respected_and_a_refused_key_stops_at_once(tmp_path):
    r = recorder(tmp_path, [br.FetchError("HTTP 429", 429, 300), feed(("a", NEAR, T0))], Clock())
    r.run(seconds=320)
    assert [t - T0 for t in r.calls] == [0, 300]
    refused = recorder(tmp_path / "b", [br.FetchError("HTTP 401", 401)], Clock())
    assert refused.run(seconds=500) == "the key was refused (HTTP 401)" and len(refused.calls) == 1


def test_stops_when_disk_space_is_low(tmp_path):
    r = recorder(tmp_path, [feed()], Clock(), free=24.9)
    assert "below 25 GB" in r.run(seconds=100) and r.calls == []


def test_stop_command_and_status(tmp_path, capsys):
    clock = Clock()
    r = recorder(tmp_path, [feed(("a", NEAR, T0))], clock)
    plain = clock.sleep

    def sleep(seconds):
        plain(seconds)
        if clock.t >= T0 + 45:
            br.main(["stop"], folder=tmp_path)

    r.sleep = sleep
    assert r.run() == "stop command" and not (tmp_path / "STOP").exists()
    text = br.status(tmp_path, now=clock.t)
    assert text.startswith("stopped: stop command") and "rows saved 1" in text
    assert br.status(tmp_path / "none") == "never started"


def test_without_a_key_it_waits(tmp_path, capsys):
    env = tmp_path / ".env"
    env.write_text("")
    assert br.main(["start"], env=env, folder=tmp_path / "live") == 0
    assert capsys.readouterr().out.strip() == "WAITING FOR API KEY"


def test_salt_is_made_once_without_touching_the_key(tmp_path):
    env = tmp_path / ".env"
    env.write_bytes(f"{br.KEY_NAME}={KEY}".encode())  # no newline at the end
    first = br.salt(env)
    assert br.salt(env) == first and len(first) == 64
    assert br.read_env(env) == {br.KEY_NAME: KEY, br.SALT_NAME: first}


def reply(status=200, content=b"", headers=None):
    return SimpleNamespace(status_code=status, content=content, headers=headers or {})


def test_key_goes_in_the_header_only_and_is_not_sent_on_a_redirect():
    seen = []

    def get(url, **how):
        seen.append((url, how))
        return reply(302, headers={"Location": "https://files.example/x"}) if len(seen) == 1 else reply(content=b"ok")

    assert br.http_fetch(PILOT["recorder"], KEY, get) == b"ok"
    first, second = seen
    assert first[1]["headers"] == {"x-api-key": KEY} and first[1]["allow_redirects"] is False
    assert KEY not in first[0] + json.dumps(first[1]["params"])
    assert "headers" not in second[1] and "params" not in second[1]


def test_the_key_never_shows_in_errors_logs_or_output(tmp_path, capsys):
    def get(url, **how):
        raise ConnectionError(f"failed: {url}?key={KEY} headers={how.get('headers')}")

    clock = Clock()
    r = br.Recorder(PILOT, tmp_path, "s", lambda: br.http_fetch(PILOT["recorder"], KEY, get), clock.now,
                    clock.sleep, lambda _: 100)
    r.run(seconds=100)
    assert r.stats["errors"] >= 1
    text = b"".join(p.read_bytes() for p in tmp_path.iterdir()).decode("utf-8", "replace")
    assert KEY not in text + capsys.readouterr().out + br.status(tmp_path)
    with pytest.raises(br.FetchError, match="^HTTP 500$"):
        br.http_fetch(PILOT["recorder"], KEY, lambda *a, **k: reply(500, b"key was " + KEY.encode()))


def test_a_reply_that_is_not_a_feed_is_an_error(tmp_path):
    with pytest.raises(br.FetchError, match="not a GTFS-RT feed"):
        br.parse_feed(b"<html>error</html>")


def test_a_vehicle_id_inside_the_trip_id_is_not_saved(tmp_path):
    message = gtfs_realtime_pb2.FeedMessage()
    message.ParseFromString(feed(("DL1PC0003", NEAR, T0)))
    message.entity[0].vehicle.trip.trip_id = "534_DL1PC0003_06_00"
    r = recorder(tmp_path, [message.SerializeToString()], Clock())
    r.poll()
    row, = rows(tmp_path)
    assert row["trip_id"] is None and row["route_id"] == "r1" and r.stats["ids_blanked"] == 1


def test_a_blank_status_is_made_again_from_the_log(tmp_path):
    """As found on 24 December 2026 after a power cut: the right length, but only zero bytes."""
    lines = [{"time": "2026-12-24T13:09:04+00:00", "what": "start"},
             {"time": "2026-12-24T13:09:06+00:00", "what": "poll", "saved": 7},
             {"time": "2026-12-24T13:09:36+00:00", "what": "poll", "saved": 5}]
    (tmp_path / "recorder.log").write_text("\n".join(map(json.dumps, lines)) + '\n{"time": "2026-1', encoding="utf-8")
    (tmp_path / "status.json").write_bytes(b"\0" * 263)
    br.repair(tmp_path)
    state = br.read_state(tmp_path / "status.json")
    assert (state["running"], state["good"], state["rows"]) == (False, 2, 12)
    assert br.status(tmp_path).startswith("stopped: it was cut off")
    assert next(tmp_path.glob("status.damaged-*")).read_bytes() == b"\0" * 263
