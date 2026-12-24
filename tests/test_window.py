"""Recent bus speeds use the last 30 minutes, which the app keeps itself: the recorder is not changed.

Expected results written before the code. FICTIONAL road and buses (test_traffic.py).
"""
from datetime import datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import bus_recorder
import live_bus
from test_api import roads, world  # noqa: F401  (world is a fixture)
from test_reroute import buses, start, wait
from test_traffic import NOW, recorder, rows, two_way

AT = datetime(2026, 12, 24, 10, 20, tzinfo=timezone.utc)


def test_a_pass_25_minutes_old_counts_and_one_31_minutes_old_does_not():
    network, links = two_way()
    assert live_bus.speeds_from(rows(6, end=NOW - timedelta(minutes=25)), network, links, NOW)
    assert live_bus.speeds_from(rows(6, end=NOW - timedelta(minutes=31)), network, links, NOW) == {}


def write(path, *minutes_ago, now=AT):
    found = [{"bus": f"b{m}", "route_id": "r", "trip_id": "t", "lat": 28.56, "lon": 77.21, "speed_mps": None,
              "bearing": None, "position_time": now - timedelta(minutes=m), "fetched_time": now - timedelta(minutes=m)}
             for m in minutes_ago]
    pq.write_table(pa.Table.from_pylist(found, schema=bus_recorder.SCHEMA), path)


def kept(source, now=AT):
    return sorted(int(r["bus"][1:]) for r in source.gather(now))


def test_rows_stay_after_the_recorder_has_dropped_them_and_go_after_45_minutes(tmp_path):
    source = live_bus.RecentBuses(tmp_path / "recent.pq")
    write(tmp_path / "recent.pq", 19, 1)
    assert kept(source) == [1, 19]
    write(tmp_path / "recent.pq", 1)
    assert kept(source) == [1, 19]
    assert kept(source, AT + timedelta(minutes=30)) == [1]  # the other is 49 minutes old by then


def test_finished_hours_fill_a_cold_start_and_the_hour_being_written_is_never_opened(tmp_path, monkeypatch):
    write(tmp_path / "recent.pq", 2)
    write(tmp_path / "buses_20261224T09Z.parquet", 22, 40)  # 09:58 and 09:40: a finished hour
    write(tmp_path / "buses_20261224T10Z.parquet", 15)  # the hour the recorder is writing now
    opened = []
    real = live_bus.read
    monkeypatch.setattr(live_bus, "read", lambda path: opened.append(path.name) or real(path))
    assert kept(live_bus.RecentBuses(tmp_path / "recent.pq")) == [2, 22, 40]
    assert "buses_20261224T10Z.parquet" not in opened


def test_the_trip_says_how_old_the_bus_data_on_its_route_is(world):
    trip = start(world)
    state = wait(world, trip)
    assert state["route"]["bus_data_at"] is None
    buses(world, "B-C", 30, minutes_old=20)
    state = wait(world, trip)
    oldest, newest = state["route"]["bus_data_at"]
    assert oldest == newest and abs(world.clock().timestamp() - newest - 20 * 60) < 40


@pytest.mark.parametrize("damaged", [b"\0" * 263, b"", b'{"running": tr'], ids=["zeros", "empty", "cut off"])
def test_a_status_file_damaged_by_a_power_cut_stops_neither_the_recorder_nor_the_app(tmp_path, damaged):
    (tmp_path / "status.json").write_bytes(damaged)
    assert "NOT RUNNING" in bus_recorder.status(tmp_path)  # the app prints this when it starts
    clock = [NOW.timestamp()]
    recorder(tmp_path, clock, "a").poll()  # and the recorder can be started again
