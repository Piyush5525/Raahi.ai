"""Area 7, the authority and SIMULATED public alerts. Expected results: other/docs/backend_test_plan.md."""
import ast
import json
import socket

import pytest

from wf_world import ROOT, line, until, w  # noqa: F401

SOUTH = line(0, 3500, 0, 2900)


def public(w):
    return [e for box in ("authority", "service", "driver:driver") for e in w.events(box) if e["type"] in ("public_alert_started", "public_alert_moved")]


def test_the_authority_is_told_before_anybody_else(w):
    case = w.case("patient_on_board")
    first = w.events("authority")[0]
    others = [e for box in ("sending:demo-north", "receiving:demo-south", "service", "driver:driver") for e in w.events(box) if e["data"].get("step") == "patient_on_board"]
    assert first["type"] == "emergency_started" and len(others) == 4 and all(first["id"] < e["id"] and first["at"] <= e["at"] for e in others)
    w.act(case, "approve_public")
    w.steps(case, "on_the_way")
    w.drive(case, SOUTH)
    started = {box: w.events(box, "public_alert_started")[0]["id"] for box in ("authority", "service", "driver:driver")}
    assert started["authority"] < min(started["service"], started["driver:driver"])


@pytest.mark.parametrize("priority", ["urgent", "stable"])
def test_only_a_critical_patient_is_an_emergency_for_the_authority(w, priority):
    case = w.case("on_the_way", priority=priority)
    w.drive(case, SOUTH)
    assert w.events("authority") == [] and w.get("authority", "/alerts")["alerts"] == [] and w.flow.store.case(case)["alert_id"] is None


def test_nothing_public_before_approval(w):
    case = w.case("on_the_way")
    w.drive(case, line(0, 3500, 0, 0))
    w.act(case, "acknowledge")
    w.act(case, "clearing")
    w.drive(case, line(0, -50, 0, -400))
    for action in ("pause_public", "resume_public", "stop_public"):
        w.act(case, action, 409)
    assert public(w) == [] and w.alert(case)["public"] == []


@pytest.mark.parametrize("off, on", [("pause_public", "resume_public"), ("stop_public", "approve_public"), ("pause_public", "approve_public")])
def test_pause_or_stop_and_go_on(w, off, on):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, SOUTH)
    seen = w.act(case, off)
    assert seen["public"][-1]["state"] == "ended" and seen["public_approval"]["state"] == {"pause_public": "paused", "stop_public": "stopped"}[off]
    before = len(public(w))
    w.drive(case, line(0, 2850, 0, 1500))
    w.act(case, off)  # again: nothing new
    assert len(public(w)) == before
    if off == "stop_public":
        w.act(case, "resume_public", 409)
    w.act(case, on)
    w.drive(case, line(0, 1450, 0, 1200))
    assert w.alert(case)["public"][-1]["state"] == "active" and len(w.alert(case)["public"]) == 2


@pytest.mark.parametrize("why", ["decline", "change"])
def test_a_new_destination_needs_a_new_approval(w, why):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, SOUTH)
    if why == "decline":
        w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})
        w.act(case, "approve_public", 409)  # nobody knows where to yet
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    alert = w.alert(case)
    assert alert["public"][-1]["end_reason"] == "the destination changed" and alert["public_approval"] == {"state": "needs_approval", "approved_at": None, "approved_by": None}
    assert len(w.events("authority", "public_approval_needed")) == 1
    before = len(public(w))
    w.drive(case, line(0, 2850, 0, 1800))
    assert len(public(w)) == before
    w.act(case, "approve_public")
    w.drive(case, line(0, 1750, 0, 1500))
    assert len(public(w)) > before


@pytest.mark.parametrize("how", ["cancel", "arrive", "replace"])
def test_the_end_ends_everything(w, how):
    case = w.case("on_the_way")
    alert = w.flow.store.case(case)["alert_id"]
    w.act(case, "approve_public")
    w.drive(case, SOUTH)
    if how == "cancel":
        w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"})
    elif how == "arrive":
        w.steps(case, "reached_hospital")
    else:
        w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-03", "reason": "breakdown"})
    seen = w.get("authority", f"/alerts/{alert}")
    assert seen["ended_at"] and seen["position"] is None and all(a["state"] == "ended" for a in seen["public"])
    assert [e["type"] for e in w.events("authority")][-2:] == ["public_alert_ended", "emergency_ended"]
    w.post("authority", f"/alerts/{alert}/action", {"action": "approve_public"}, 409)
    assert w.get("authority", "/alerts")["alerts"] == []
    if how == "replace":  # another ambulance is another trip: nothing carries over
        w.steps(case, "on_the_way", "AMB-03")
        assert w.alert(case)["public_approval"]["state"] == "not_approved"


def test_at_most_one_area_and_no_place_twice(w):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    path = line(0, 3500, 0, 1000) + line(0, 1000, 2000, 1000) + line(2000, 1000, 0, 1000) + line(0, 1000, 0, -1000)  # out and back again
    for p in path:
        w.drive(case, [p])
        assert sum(a["state"] == "active" for a in w.alert(case)["public"]) <= 1
    places = [(e["data"]["public_alert"]["area"]["lat"], e["data"]["public_alert"]["area"]["lon"]) for e in w.events("authority")
              if e["type"] in ("public_alert_started", "public_alert_moved")]
    from arrival import metres
    assert min(metres(a, b) for i, a in enumerate(places) for b in places[:i]) > 100
    assert any(a["end_reason"] == "the road ahead was already warned in this trip" for a in w.alert(case)["public"])


def test_every_public_alert_says_simulated_and_reaches_nobody(w):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, line(0, 3500, 0, 1500))
    events = public(w)
    assert len(events) > 5
    for e in events:
        p = e["data"]["public_alert"]
        assert e["simulated"] and p["simulated"] and p["label"] == "SIMULATED" and p["sent"] == {"channel": "SIMULATED", "simulated": True, "people_reached": 0}
        assert "SIMULATED" in e["text"]["en"] and "SIMULATED" in e["text"]["hi"]


def test_the_sender_of_alerts_gets_every_start_move_and_end(tmp_path, monkeypatch):
    """What a real service would be asked to do, later and with permission: exactly this, and nothing without approval."""
    import api_service
    from wf_world import World, quick_scrypt

    monkeypatch.setattr(api_service, "scrypt", quick_scrypt)
    calls = []

    class Listening:
        def start(self, alert, warned=()):
            calls.append(("start", alert["id"], len(warned)))
            return {"channel": "SIMULATED", "simulated": True, "people_reached": 0}

        def move(self, alert, warned=()):
            calls.append(("move", alert["id"], len(warned)))

        def stop(self, alert):
            calls.append(("stop", alert["id"], None))

    w = World(tmp_path, sender=Listening())
    case = w.case("on_the_way")
    w.drive(case, SOUTH)
    assert calls == []
    w.act(case, "approve_public")
    w.drive(case, line(0, 2850, 0, 1800))
    w.steps(case, "reached_hospital")
    kinds = [c[0] for c in calls]
    assert kinds[0] == "start" and kinds[-1] == "stop" and set(kinds[1:-1]) == {"move"} and len({c[1] for c in calls}) == 1
    assert [c[2] for c in calls[:-1]] == list(range(len(calls) - 1)), "the places warned before are given along"
    w.flow.store.db.close()


FILES = ("workflow", "workflow_api", "workflow_store", "workflow_text", "alert_sender", "alert_area", "arrival", "note_reader")
SENDING = {"requests", "httpx", "urllib3", "aiohttp", "smtplib", "ssl", "socket", "http", "twilio", "boto3", "firebase_admin", "pywebpush", "telnetlib", "ftplib",
           "websockets", "subprocess", "webbrowser", "paho", "serial", "win32com", "importlib", "ctypes", "vonage", "plivo", "telegram"}


def test_no_code_of_the_workflow_can_reach_anybody():
    for name in FILES:
        tree = ast.parse(((ROOT.parent / "ML" if name == "note_reader" else ROOT) / "src" / f"{name}.py").read_text(encoding="utf-8"))
        used = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {u.split(".")[0] for u in used} & SENDING, name
        assert not {u for u in used if u.startswith("urllib") and u != "urllib.parse"}, name  # parse only builds the map link
        called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert not called & {"exec", "eval", "__import__"}, name
    tree = ast.parse((ROOT / "src" / "alert_sender.py").read_text(encoding="utf-8"))
    assert [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)] == ["SimulatedSender"]


def test_a_whole_case_makes_no_connection_to_another_computer(w, monkeypatch):
    tried = []

    def watched(real):
        def connect(self, address, *more):
            if self.family in (socket.AF_INET, socket.AF_INET6) and address[0] not in ("127.0.0.1", "::1"):
                tried.append(address)
                raise AssertionError(f"a connection to {address}")
            return real(self, address, *more)
        return connect

    def lookup(host, *more, **named):
        if host not in ("127.0.0.1", "::1", "localhost", None):
            tried.append(host)
            raise AssertionError(f"a name was looked up: {host}")
        return real_lookup(host, *more, **named)

    real_lookup = socket.getaddrinfo
    monkeypatch.setattr(socket.socket, "connect", watched(socket.socket.connect))
    monkeypatch.setattr(socket.socket, "connect_ex", watched(socket.socket.connect_ex))
    monkeypatch.setattr(socket.socket, "sendto", lambda self, *a: tried.append(a))
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    with pytest.raises(AssertionError):  # the watch itself works
        socket.create_connection(("192.0.2.1", 9), 1)
    tried.clear()
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    with w.live("authority") as ws:
        w.drive(case, line(0, 3500, 0, 0))
        w.post("driver", f"/cases/{case}/help")
        w.steps(case, "handover_done")
        w.tick(400, 1)
        w.post("receiver", f"/cases/{case}/received")
        until(ws, "emergency_ended")
    assert tried == [] and "https://www.google.com/maps" not in json.dumps(w.events("authority"))
