"""Area 5, the server stops in the middle of a case. Expected results: other/docs/backend_test_plan.md."""
import json
import subprocess
import sys
import time

import pytest

from wf_world import ROOT, STEPS, at, line, w  # noqa: F401

USERS = ("sender", "dispatcher", "driver", "receiver")


def everything(w, case):
    """All that the users can see, except the arrival estimate: that is not kept but worked out again."""
    out = {}
    for u in USERS if w.flow.store.case(case)["ambulance"] else ("sender", "dispatcher", "receiver"):
        out[u] = [w.get(u, f"/cases/{case}"), w.get(u, f"/cases/{case}/timeline"), w.get(u, f"/cases/{case}/audit"), w.get(u, "/events")]
    out["authority"] = [w.get("authority", "/alerts?open_only=false"), w.get("authority", "/events")]
    for seen in [v[0] for v in out.values()] + out["authority"][0]["alerts"]:
        seen.pop("eta", None)
    return json.loads(json.dumps(out))


@pytest.mark.parametrize("step", [None, "assigned", *STEPS])
def test_nothing_is_lost_or_sent_again(w, step):
    case = w.case(step)
    if step in ("patient_on_board", "on_the_way"):
        w.act(case, "acknowledge")
        w.act(case, "approve_public")
    if step == "on_the_way":
        w.drive(case, line(0, 3500, 0, 2800))
        assert w.alert(case)["public"][-1]["state"] == "active"
    before = everything(w, case)
    w.restart()
    w.flow.tick()
    assert everything(w, case) == before  # with the same logins, too


def test_a_restart_does_not_repeat_near_messages_or_areas(w):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    for part in (line(0, 3500, 0, 1500), line(0, 1450, 0, -500), line(0, -550, 0, -2300)):
        w.drive(case, part)
        w.restart()
    assert [e["data"]["within"] for e in w.events("receiving:demo-south", "ambulance_near")] == [10, 5]
    places = [a["area"] for a in (e["data"]["public_alert"] for e in w.events("authority") if e["type"] in ("public_alert_started", "public_alert_moved"))]
    assert len(places) == len({json.dumps(p) for p in places})
    assert len(w.events("authority", "public_alert_started")) == 1


def test_an_answer_reminder_that_fell_due_comes_once(w):
    w.case(answer=None)
    w.restart(away=1000)  # eight intervals
    w.flow.tick()
    w.flow.tick()
    assert len(w.events("receiving:demo-south", "hospital_reminder")) == len(w.events("sending:demo-north", "hospital_no_answer")) == 1
    w.restart()
    w.tick(119)
    assert len(w.events("receiving:demo-south", "hospital_reminder")) == 1
    w.tick(2)
    assert len(w.events("receiving:demo-south", "hospital_reminder")) == 2


def test_the_hospital_is_reminded_before_a_case_closes_unconfirmed(w):
    """The server was off for the whole half hour: the hospital has never been asked."""
    case = w.case("handover_done")
    w.restart(away=2400)
    w.flow.tick()
    assert len(w.events("receiving:demo-south", "handover_reminder")) == 1
    assert w.flow.store.case(case)["status"] == "waiting_for_confirmation"
    w.tick(301, 1)
    assert w.flow.store.case(case)["status"] == "closed_unconfirmed"
    assert len(w.events("receiving:demo-south", "handover_reminder")) == 1


def test_an_area_does_not_outlive_a_long_stop(w):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, line(0, 3500, 0, 2800))
    w.restart(away=300)
    w.flow.tick()
    area = w.alert(case)["public"][-1]
    assert area["state"] == "ended" and area["end_reason"] == "the ambulance position was lost"
    assert w.alert(case)["public_approval"]["state"] == "approved"
    w.drive(case, line(0, 1000, 0, 800))
    assert w.alert(case)["public"][-1]["state"] == "active", "the approval still holds"


SERVER = """
import sys; sys.path[:0] = [sys.argv[1] + "/tests", sys.argv[1] + "/src"]
import wf_world, uvicorn, threading
from datetime import datetime, timezone
w = wf_world.World.__new__(wf_world.World)
w.__dict__.update(db=__import__("pathlib").Path(sys.argv[2]), clock=lambda: datetime.now(timezone.utc), reader=wf_world.Off(), sender=None, rules=wf_world.RULES, tokens={}, seq=0)
wf_world.api_service.scrypt = wf_world.quick_scrypt
w.start(); threading.Thread(target=w.flow.run, daemon=True).start()
uvicorn.run(w.app, host="127.0.0.1", port=int(sys.argv[3]), log_level="warning")
"""


def test_a_real_server_killed_while_it_is_writing(tmp_path):
    """A separate process, ended without warning five times while a driver sends positions and taps. What the server
    had answered with 200 is there afterwards, once."""
    import socket

    import httpx
    import psutil

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base, tokens = f"http://127.0.0.1:{port}/api", {}

    def begin():
        p = subprocess.Popen([sys.executable, "-c", SERVER, str(ROOT), str(tmp_path / "wf.db"), str(port)])
        for _ in range(300):
            try:
                httpx.get(f"http://127.0.0.1:{port}/health")
                return p
            except httpx.TransportError:
                time.sleep(0.1)
        raise AssertionError("the server did not start")

    def call(user, path, body=None):
        if user not in tokens:
            tokens[user] = httpx.post(base + "/login", json={"username": user, "password": f"secret-{user}"}).json()["token"]
        head = {"Authorization": f"Bearer {tokens[user]}"}
        return httpx.post(base + path, json=body, headers=head) if body is not None else httpx.get(base + path, headers=head)

    def kill(p):
        for one in [*psutil.Process(p.pid).children(recursive=True), psutil.Process(p.pid)] if p.poll() is None else []:  # the venv python starts another
            one.kill()  # only the server this test started, by its handle; never a signal to a console
        p.wait(10)

    p = begin()
    try:
        case = call("sender", "/cases", {"priority": "critical", "reason": "x", "needs": ["oxygen"], "age_group": "adult", "ambulance_type": "basic",
                                         "receiving_hospital": "demo-south", "contact_person": "desk", "staff_confirmed": True}).json()["id"]
        assert call("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-01"}).status_code == 200
        done = []
        for step in STEPS[:6]:
            assert call("driver", f"/cases/{case}/steps", {"step": step}).status_code == 200
            done.append(step)
            sending = subprocess.Popen([sys.executable, "-c", f"""
import httpx
for k in range(400):
    try: httpx.post("{base}/cases/{case}/position", json={{"lat": {at(0, 3000)["lat"]}, "lon": {at(0, 3000)["lon"]}}}, headers={{"Authorization": "Bearer {tokens['driver']}"}})
    except Exception: break
"""])
            time.sleep(0.6)
            kill(p)
            sending.wait(20)
            p = begin()
            line_ = call("sender", f"/cases/{case}/timeline").json()
            assert [s["step"] for s in line_["steps"] if s["step"] in STEPS] == done
        kinds = [(e["type"], e["data"].get("step")) for e in call("sender", "/events").json()["events"]]
        assert len(kinds) == len(set(kinds)), kinds
        assert call("driver", f"/cases/{case}/steps", {"step": "handover_done"}).status_code == 200
        assert call("receiver", f"/cases/{case}/received", {}).json()["status"] == "closed"
    finally:
        kill(p)
