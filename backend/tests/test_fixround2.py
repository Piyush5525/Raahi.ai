"""Fix round 2: tagged-locked gates, gate labels, recorder Ctrl+C, no signals to others.
Expected results written before the code. FICTIONAL map as in test_api.py."""
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

import pytest
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bus_recorder as br  # noqa: E402
import isolate  # noqa: E402
from route_engine import CLOSED, Update  # noqa: E402
from route_map import gate_labels  # noqa: E402
from test_api import Fictional, kinds, latlon, roads, world  # noqa: E402, F401
from test_bus_recorder import NEAR, T0, Clock, feed, recorder  # noqa: E402
from test_fixround import gate, gated, mark, restart  # noqa: E402

LOCKED = "no confirmed route: locked gate"


# ---- only reachable through a locked gate ----------------------------------

def test_no_guidance_through_a_locked_gate_to_the_destination():
    w = gated(("CD", {"locked_tag": True}))
    trip = w.trip()
    assert trip.route is None and LOCKED in trip.message and trip.locked_by == ["gate-CD"]


def test_no_guidance_through_a_locked_gate_from_the_start():
    from route_engine import Trip

    w = gated(("CD", {"locked_tag": True}))
    trip = Trip(w.engine, (1500, 0), (0, 0))
    assert trip.route is None and LOCKED in trip.message and trip.locked_by == ["gate-CD"]


def test_a_tagged_lock_counts_even_for_a_trip_that_ends_inside_a_private_area():
    w = gated(("CD", {"restricted": True, "locked_tag": True}))
    assert w.trip().route is None


def test_a_closed_road_is_not_blamed_on_a_gate():
    w = gated(("BC", {}))
    w.engine.board.apply(Update("closure", 1, CLOSED, (w.id("C", "D"),)))
    trip = w.trip()
    assert trip.route is None and LOCKED not in trip.message and trip.locked_by == []


def test_opening_the_gate_gives_the_route_back():
    w = gated(("CD", {"locked_tag": True}))
    trip = w.trip()
    w.engine.marks["gate-CD"] = "open"
    trip.check()
    assert trip.route and trip.locked_by == [] and trip.version == 2


def test_the_next_locked_gate_is_named_when_one_is_opened():
    w = gated(("AB", {"locked_tag": True}), ("CD", {"locked_tag": True}))
    trip = w.trip()
    assert sorted(trip.locked_by) == ["gate-AB", "gate-CD"]
    w.engine.marks["gate-AB"] = "open"
    trip.check()
    assert trip.route is None and trip.locked_by == ["gate-CD"] and trip.version == 2


def locked_world(world):
    engine = world.service.env.engine
    engine.set_gates([gate(engine, "CD", locked_tag=True)])


def open_gate(world, user="op1", version=0, state="open"):
    return world.post(user, "/gates/gate-CD/status",
                      {"state": state, "reason": "guard confirmed", "expected_version": version})


def listed(world):
    return world.get("op1", "/gates").json()["gates"]


def test_driver_is_told_and_shown_the_gate_and_the_operator_is_alerted(world):
    locked_world(world)
    trip = world.trip()
    assert trip["route"] is None and LOCKED in trip["message"] and [g["id"] for g in trip["gates"]] == ["gate-CD"]
    assert [a for a in trip["alerts"] if a["kind"] == "no_route" and a.get("locked_gate")]
    for x in (0, 10, 20):
        world.at(trip["id"], x)
    (shown,) = listed(world)
    assert shown["id"] == "gate-CD" and shown["alert"]["trips"] == 1 and shown["tagged_locked"]


def test_the_alert_stays_after_the_trip_ends_and_after_a_restart(world, tmp_path):
    locked_world(world)
    trip = world.trip()
    world.post("driver1", f"/trips/{trip['id']}/end")
    env = Fictional()
    env.engine.set_gates([gate(env.engine, "CD", locked_tag=True)])
    restart(world, tmp_path, env)
    assert listed(world)[0]["alert"]["trips"] == 1


def test_marking_the_gate_answers_the_alert_and_opens_the_way(world):
    locked_world(world)
    trip = world.trip()
    reply = open_gate(world)
    assert reply.status_code == 200 and reply.json()["audit"][-1]["reason"] == "guard confirmed"
    state = world.state(trip["id"])
    assert roads(state) == "ABCD" and state["gates"] == [] and "no_route" not in kinds(state)
    assert listed(world)[0]["alert"] is None


def test_confirming_the_lock_answers_the_alert_and_a_new_trip_raises_it_again(world):
    locked_world(world)
    world.trip()
    assert open_gate(world, state="locked").status_code == 200
    assert listed(world)[0]["alert"] is None
    world.trip(user="driver2")
    assert listed(world)[0]["alert"]["trips"] == 1


def test_a_trip_that_loses_its_route_to_the_same_gate_again_raises_a_new_alert(world):
    locked_world(world)
    trip = world.trip()
    assert open_gate(world).status_code == 200
    assert open_gate(world, version=1, state="locked").status_code == 200
    world.at(trip["id"], 0)
    assert world.state(trip["id"])["route"] is None
    assert listed(world)[0]["alert"]["trips"] == 1


# ---- labels for gates (metres) ---------------------------------------------

def line(a, b):
    return LineString([a, b])


def test_a_gate_is_named_by_the_nearest_landmark_then_road():
    landmarks = [("City Hospital", (60, 0)), ("Far Temple", (900, 0))]
    near_road = [("Ring Road", line((-500, 0), (500, 0))), ("Lodhi Road", line((-500, 100), (500, 100)))]
    assert gate_labels([("Ring Road", (0, 0), "")], landmarks, near_road) == ["Gate on Ring Road, near City Hospital"]
    assert gate_labels([("Ring Road", (0, 0), "")], [], near_road) == ["Gate on Ring Road, near Lodhi Road"]


def test_a_gate_with_nothing_named_nearby_says_so_and_invents_nothing():
    assert gate_labels([("", (0, 0), "")], [("Far Temple", (900, 0))], []) == \
        ["Gate on an unnamed road, no named place within 300 m"]


def test_the_gates_own_name_is_kept():
    assert gate_labels([("", (0, 0), "Gate 3")], [("City Hospital", (60, 0))], []) == \
        ["Gate 3 on an unnamed road, near City Hospital"]


def test_gates_that_would_share_a_label_are_told_apart_by_where_they_are():
    labels = gate_labels([("", (100, 0), ""), ("", (0, 0), "")], [("City Hospital", (60, 0))], [])
    assert labels == ["Gate on an unnamed road, near City Hospital (40 m east of it)",
                      "Gate on an unnamed road, near City Hospital (60 m west of it)"]


# ---- recorder: one Ctrl+C is ignored ---------------------------------------

def press():
    """What Ctrl+C does in this process, without sending anything to anyone."""
    signal.getsignal(signal.SIGINT)(signal.SIGINT, None)


def recording(tmp_path, at):
    """Runs for 100 s, pressing Ctrl+C at the given seconds."""
    clock, due = Clock(), list(at)
    r = recorder(tmp_path, [feed(("a", NEAR, T0))] * 10, clock)
    plain = clock.sleep

    def sleep(seconds):
        plain(seconds)
        while due and clock.t >= T0 + due[0]:
            due.pop(0)
            press()

    r.sleep = sleep
    return r.run(seconds=100)


def test_one_ctrl_c_is_ignored(tmp_path, capsys):
    before = signal.getsignal(signal.SIGINT)
    assert recording(tmp_path, [10]) == "time limit reached"
    assert "press Ctrl+C again within 5 seconds to stop" in capsys.readouterr().out
    assert signal.getsignal(signal.SIGINT) is before


def test_two_ctrl_c_within_5_seconds_stop(tmp_path):
    assert recording(tmp_path, [10, 13]) == "Ctrl+C"


def test_two_ctrl_c_further_apart_do_not_stop(tmp_path):
    assert recording(tmp_path, [10, 18]) == "time limit reached"


# ---- nothing here can signal another program -------------------------------

SENDS = re.compile(r"os\.kill\(|killpg|send_signal|GenerateConsoleCtrlEvent|CTRL_C_EVENT|CTRL_BREAK_EVENT|taskkill|"
                   r"Stop-Process|raise_signal|pkill")


def test_no_code_of_ours_sends_a_signal():
    whole = ROOT.parent
    files = [whole / "start.py", *(p for part in ("backend/src", "ML/src", "frontend/e2e", "backend/tests", "ML/tests") for p in (whole / part).glob("*.py"))]
    assert len(files) > 120  # the folders were found
    found = [f"{f.name}: {m}" for f in files if f != Path(__file__) for m in SENDS.findall(f.read_text(encoding="utf-8"))]
    assert found == []


@pytest.mark.skipif(os.name != "nt", reason="consoles are a Windows matter")
def test_a_child_started_the_isolated_way_is_not_on_our_console():
    ask = ("import ctypes; a=(ctypes.c_uint32*64)(); n=ctypes.windll.kernel32.GetConsoleProcessList(a,64);"
           "print(','.join(str(a[i]) for i in range(n)))")
    with isolate.children():
        out = subprocess.run([sys.executable, "-c", ask], capture_output=True, text=True).stdout
    assert str(os.getpid()) not in out.strip().split(",")


def test_isolation_is_undone_afterwards():
    before = subprocess.Popen.__init__
    with isolate.children():
        pass
    assert subprocess.Popen.__init__ is before
