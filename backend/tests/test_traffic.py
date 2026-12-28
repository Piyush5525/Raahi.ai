"""Traffic sources, best first, and recent bus speeds. FICTIONAL road and buses. Expected results written first."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import bus_recorder  # noqa: E402
import live_bus  # noqa: E402
from eta_network import Edge, Network, build_links  # noqa: E402
from eta_times import Links  # noqa: E402
from route_engine import Speed  # noqa: E402
from traffic import Traffic  # noqa: E402

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
BASE = [Speed(30, 24, 36, "b usual bus"), Speed(20, 14, 26, "d assumption")]


def test_without_live_data_the_base_speed_is_used():
    traffic = Traffic(BASE)
    assert [s.source for s in traffic.speeds(NOW)] == ["b usual bus", "d assumption"]


def test_a_recent_bus_speed_is_preferred_and_carries_its_age():
    traffic = Traffic(BASE)
    traffic.set_recent({0: (Speed(12, 10, 14, "a recent bus"), NOW - timedelta(minutes=4))})
    first, second = traffic.speeds(NOW)
    assert (first.source, first.kmh, first.age_s) == ("a recent bus", 12, 240)
    assert second.source == "d assumption" and second.age_s is None


def test_a_bus_speed_older_than_30_minutes_is_not_used():
    traffic = Traffic(BASE)
    traffic.set_recent({0: (Speed(12, 10, 14, "a recent bus"), NOW - timedelta(minutes=31))})
    assert traffic.speeds(NOW)[0].source == "b usual bus"


@pytest.mark.parametrize("level, share", [("slow", 0.5), ("heavy", 0.2)])
def test_simulated_traffic_is_labelled_and_slows_the_normal_speed(level, share):
    traffic = Traffic(BASE)
    traffic.simulate([0], level)
    speed = traffic.speeds(NOW)[0]
    assert speed.source == "SIMULATED traffic" and speed.kmh == pytest.approx(30 * share)
    traffic.simulate([0], "clear")
    assert traffic.speeds(NOW)[0].source == "b usual bus"


def test_a_slowdown_is_judged_against_the_normal_speed():
    traffic = Traffic(BASE)
    assert not traffic.slowed([0, 1], NOW)
    traffic.set_recent({0: (Speed(12, 10, 14, "a recent bus"), NOW)})  # 40 % of the usual 30
    assert traffic.slowed([0], NOW) == {0} and not traffic.slowed([1], NOW)


def test_the_sources_and_their_shares_are_listed():
    traffic = Traffic(BASE)
    traffic.set_recent({0: (Speed(12, 10, 14, "a recent bus"), NOW)})
    shares = traffic.shares(NOW, [100.0, 300.0])
    assert shares == {"a recent bus": 0.25, "d assumption": 0.75}
    assert [s["source"] for s in traffic.status(NOW)] == ["recent bus speed", "usual bus or road-type speed"]


# ---- recent bus speeds from the recorder's rolling file -----------------------------------------------------------

def two_way():
    """A straight 1 km two-way road in two 500 m parts."""
    edges = []
    for u, v, a, b in (("A", "B", 0, 500), ("B", "C", 500, 1000)):
        edges.append(Edge(u, v, LineString([(a, 0), (b, 0)]), "primary", "Main Road"))
        edges.append(Edge(v, u, LineString([(b, 0), (a, 0)]), "primary", "Main Road"))
    network = Network(edges)
    return network, Links(network, build_links(network))


def rows(buses, end=NOW, metres_per_s=10.0):
    """Buses driving east along the whole road, the last one arriving just before `end`."""
    out = []
    for bus in range(buses):
        arrive = end - timedelta(seconds=30 + 20 * bus)
        for x in range(0, 1001, 100):
            when = arrive - timedelta(seconds=(1000 - x) / metres_per_s)
            out.append({"bus": f"b{bus}", "route_id": "r", "trip_id": f"t{bus}", "x": float(x), "y": 2.0,
                        "t": when.timestamp(), "age_s": 10.0})
    return out


def test_recent_bus_speeds_are_matched_by_position_and_direction():
    network, links = two_way()
    found = live_bus.speeds_from(rows(6), network, links, NOW)
    east = {links.of_edge[i][0] for i, e in enumerate(network.edges) if e.line.coords[0][0] < e.line.coords[-1][0]}
    assert found and set(found) <= east, "buses driving east must not give a speed to the westbound side"
    speed, newest = next(iter(found.values()))
    assert speed.source == "a recent bus" and speed.kmh == pytest.approx(36, rel=0.05)
    assert timedelta() <= NOW - newest <= timedelta(minutes=15)


def test_too_few_buses_or_old_ones_give_no_speed():
    network, links = two_way()
    assert live_bus.speeds_from(rows(4), network, links, NOW) == {}
    assert live_bus.speeds_from(rows(6, end=NOW - timedelta(minutes=32)), network, links, NOW) == {}


def test_a_missing_or_broken_rolling_file_gives_nothing(tmp_path):
    assert live_bus.read(tmp_path / "recent.pq") is None
    (tmp_path / "recent.pq").write_bytes(b"not parquet")
    assert live_bus.read(tmp_path / "recent.pq") is None


def recorder(folder, clock, bus):
    pilot = {"centre": {"lat": 28.5645, "lon": 77.21}, "radius_m": 5000,
             "recorder": {"poll_s": 30, "gap_after_s": 90, "min_free_gb": 0, "backoff_max_s": 60}}
    r = bus_recorder.Recorder(pilot, folder, "salt", fetch=None, now=lambda: clock[0])
    r.fetch = lambda: feed(bus, clock[0])
    return r


def feed(bus, when):
    from google.transit import gtfs_realtime_pb2

    message = gtfs_realtime_pb2.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.timestamp = int(when)
    entity = message.entity.add()
    entity.id = bus
    entity.vehicle.vehicle.id = bus
    entity.vehicle.position.latitude, entity.vehicle.position.longitude = 28.5645, 77.21
    entity.vehicle.timestamp = int(when)
    return message.SerializeToString()


def test_the_recorder_keeps_a_small_rolling_file_of_the_last_20_minutes(tmp_path):
    clock = [NOW.timestamp()]
    r = recorder(tmp_path, clock, "DL1PC0001")
    r.poll()
    clock[0] += 25 * 60
    r.poll()
    kept = pq.read_table(tmp_path / "recent.pq").to_pylist()
    assert len(kept) == 1 and kept[0]["fetched_time"].timestamp() == clock[0]
    assert "DL1PC0001" not in str(kept)


def test_a_locked_rolling_file_does_not_stop_the_recorder(tmp_path):
    clock = [NOW.timestamp()]
    r = recorder(tmp_path, clock, "DL1PC0001")
    (tmp_path / "recent.pq").mkdir()  # stands for a file that cannot be replaced
    r.poll()
    assert r.stats["good"] == 1 and r.stats["rows"] == 1


# ---- the colours of the way ahead ---------------------------------------------------------------

LONG = [Speed(30, 24, 36, "b usual bus")] * 4


def levels(found):
    return [(p["fromKm"], p["toKm"], p["level"]) for p in found["parts"]]


def test_without_a_live_speed_the_way_is_unknown_and_never_clear():
    assert Traffic(LONG).ahead([0, 1, 2], [500, 500, 1000], NOW) == {"parts": [{"fromKm": 0, "toKm": 2, "level": "unknown"}], "simulated": False, "ageS": None}


@pytest.mark.parametrize("kmh, level", [(40, "clear"), (18, "clear"), (17.9, "slow"), (10.5, "slow"), (10.4, "heavy"), (0, "heavy")])
def test_a_recent_bus_speed_gives_the_colour(kmh, level):
    traffic = Traffic(LONG)
    traffic.set_recent({1: (Speed(kmh, kmh, kmh, "a recent bus"), NOW - timedelta(minutes=3))})
    found = traffic.ahead([0, 1, 2], [500, 250, 1000], NOW)
    assert levels(found) == [(0, 0.5, "unknown"), (0.5, 0.75, level), (0.75, 1.75, "unknown")]
    assert found["ageS"] == 180 and found["simulated"] is False


def test_an_old_bus_speed_is_no_live_traffic():
    traffic = Traffic(LONG)
    traffic.set_recent({0: (Speed(30, 30, 30, "a recent bus"), NOW - timedelta(minutes=31))})
    assert traffic.ahead([0], [500], NOW) == {"parts": [{"fromKm": 0, "toKm": 0.5, "level": "unknown"}], "simulated": False, "ageS": None}


@pytest.mark.parametrize("set_to, level", [("slow", "slow"), ("heavy", "heavy")])
def test_simulated_traffic_says_that_it_is_simulated_only_on_its_own_way(set_to, level):
    traffic = Traffic(LONG)
    traffic.simulate([1], set_to)
    assert levels(traffic.ahead([1], [500], NOW)) == [(0, 0.5, level)] and traffic.ahead([1], [500], NOW)["simulated"] is True
    assert traffic.ahead([0, 2], [500, 500], NOW)["simulated"] is False
    traffic.simulate([1], "clear")  # takes the simulation away: nobody has measured the road, so it is unknown again
    assert levels(traffic.ahead([1], [500], NOW)) == [(0, 0.5, "unknown")]


def test_neighbours_with_the_same_level_are_joined_and_the_oldest_age_counts():
    traffic = Traffic(LONG)
    traffic.set_recent({0: (Speed(30, 30, 30, "a recent bus"), NOW - timedelta(minutes=2)), 1: (Speed(28, 28, 28, "a recent bus"), NOW - timedelta(minutes=9)),
                        2: (Speed(5, 5, 5, "a recent bus"), NOW)})
    found = traffic.ahead([0, 1, 2, 3], [100, 200, 300, 400], NOW)
    assert levels(found) == [(0, 0.3, "clear"), (0.3, 0.6, "heavy"), (0.6, 1.0, "unknown")] and found["ageS"] == 540
