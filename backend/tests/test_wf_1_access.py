"""Area 1, access. Expected results: other/docs/backend_test_plan.md."""
import json

import pytest
from starlette.websockets import WebSocketDisconnect

from wf_world import MARK, at, line, until, w  # noqa: F401

S, A, D, R, P = "sender", "dispatcher", "driver", "receiver", "authority"
FIVE = {S, A, D, R, P}
# who may use what, from the plan of the product, not read from the code
MAY = {
    "GET /me": FIVE, "GET /options": FIVE, "GET /events": FIVE, "GET /ai": {S}, "POST /referrals/from-note": {S}, "POST /referrals/note-readings": {S}, "GET /referrals/note-readings/{n}": {S}, "POST /hospitals/shortlist": {S},
    "POST /cases": {S}, "GET /cases": {S, A, D, R}, "GET /cases/{c}": {S, A, D, R}, "POST /cases/{c}/answer": {R}, "POST /cases/{c}/hospital": {S},
    "POST /cases/{c}/cancel": {S}, "GET /ambulances": {A}, "GET /cases/{c}/ambulances": {A}, "POST /cases/{c}/assign": {A},
    "POST /cases/{c}/help/seen": {A}, "POST /cases/{c}/free-ambulance": {A}, "POST /cases/{c}/steps": {D}, "POST /cases/{c}/equipment-check": {D}, "POST /cases/{c}/help": {D},
    "GET /cases/{c}/navigation": {D}, "POST /cases/{c}/position": {D}, "POST /cases/{c}/checklist/icu_bed": {R}, "POST /cases/{c}/gate": {R},
    "POST /cases/{c}/received": {R}, "POST /cases/{c}/not-arrived": {R}, "GET /cases/{c}/timeline": {S, A, D, R}, "GET /cases/{c}/audit": {S, A, D, R},
    "GET /times": {S, A, R}, "GET /alerts": {P}, "GET /alerts/{a}": {P}, "POST /alerts/{a}/action": {P}, "POST /demo/cases/{c}/drive": {A, D}}
BODY = {"/answer": {"answer": "declined", "reason": "full"}, "/hospital": {"receiving_hospital": "demo-east", "reason": "nearer"}, "/cancel": {"reason": "sent twice"},
        "/assign": {"ambulance_id": "AMB-03", "reason": "nearer"}, "/steps": {"step": "reached_hospital"}, "/equipment-check": {"items": {"oxygen": True}},
        "/help": {"kind": "medical"}, "/position": at(0, 0), "/checklist/icu_bed": {"status": "ready"}, "/gate": {"gate": "Gate 9"}, "/not-arrived": {}, "/free-ambulance": {"reason": "crew called"},
        "/drive": {"action": "start"}, "/action": {"action": "stop_public"}, "/from-note": {"text": "a note"}, "/note-readings": {"text": "a note"}, "/shortlist": {"needs": []}}


def body(path):
    return next((b for end, b in BODY.items() if path.endswith(end)), {})


def test_the_list_above_holds_every_endpoint(w):
    real = {(m, p) for p, ms in w.app.openapi()["paths"].items() if p.startswith("/api") for m in ms}
    assert len(real) == len(MAY) + 1  # and login


@pytest.mark.parametrize("call", MAY)
def test_who_may_use_it(w, call):
    case = w.case("on_the_way")
    method, path = call.split()
    w.flow.notes.readings["n1"] = {"user": S, "at": w.clock.now.timestamp(), "typed": set(), "answer": None}
    path = path.format(c=case, a=w.flow.store.case(case)["alert_id"], n="n1")
    before = w.saved(case)
    for user in (None, "operator", *sorted(FIVE - MAY[call])):
        reply = w.raw(user, method, path, body(path) if method == "POST" else None)
        assert reply.status_code == (401 if user is None else 403), f"{user}: {reply.status_code} {reply.text}"
    bad = w.client.request(method, "/api" + path, headers={"Authorization": "Bearer made-up"}, json=body(path) if method == "POST" else None)
    assert bad.status_code == 401
    assert w.saved(case) == before, "a refused call changed something"
    for user in MAY[call]:
        assert w.raw(user, method, path, body(path) if method == "POST" else None).status_code not in (401, 403, 404, 500), user


OTHERS = {"sender2": S, "receiver2": R, "driver2": D}


@pytest.mark.parametrize("stranger", OTHERS)
def test_a_stranger_cannot_see_or_change_the_case(w, stranger):
    case = w.case("reached_hospital")
    before = w.saved(case)
    for call, may in MAY.items():
        if "{c}" in call and OTHERS[stranger] in may:
            method, path = call.split()
            path = path.format(c=case)
            reply = w.raw(stranger, method, path, body(path) if method == "POST" else None)
            assert reply.status_code == 404 and case not in reply.text, f"{call}: {reply.status_code} {reply.text}"
    assert w.raw("sender2", "POST", "/hospitals/shortlist", {"needs": [], "case_id": case}).status_code == 404
    assert w.get(stranger, "/cases")["cases"] == [] and w.get(stranger, "/events")["events"] == []
    assert w.saved(case) == before


def test_a_case_that_does_not_exist_looks_the_same_as_somebody_elses(w):
    case = w.case()
    assert w.get("sender2", f"/cases/{case}", 404) == w.get("sender2", "/cases/nothing", 404)


def test_a_hospital_that_declined_is_out(w):
    case = w.case(answer=None)
    said = w.post(R, f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})
    assert set(said) == {"id", "status", "hospital_answer"}
    heard = len(w.events("receiving:demo-south"))
    w.post(A, f"/cases/{case}/assign", {"ambulance_id": "AMB-02", "basic_reason": "none other free"})
    w.steps(case, "patient_on_board", "AMB-02")
    w.post("driver2", f"/cases/{case}/help")
    w.post(S, f"/cases/{case}/hospital", {"receiving_hospital": "demo-east"})
    w.post(S, f"/cases/{case}/cancel", {"reason": "sent twice"})
    w.get(R, f"/cases/{case}", 404)
    assert w.get(R, "/cases")["cases"] == []
    assert [e["type"] for e in w.events("receiving:demo-south")[heard:]] == []


def test_a_hospital_that_lost_the_case_is_told_once_and_is_out(w):
    case = w.case("assigned")
    w.post(S, f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    heard = w.events("receiving:demo-south")
    assert heard[-1]["type"] == "request_withdrawn"
    w.steps(case, "accepted")
    w.get(R, f"/cases/{case}", 404)
    assert w.events("receiving:demo-south") == heard


def test_a_replaced_driver_is_out(w):
    case = w.case("started")
    w.post(A, f"/cases/{case}/assign", {"ambulance_id": "AMB-03", "reason": "breakdown"})
    heard = w.events("driver:driver")
    assert heard[-1]["type"] == "job_withdrawn"
    w.post(D, f"/cases/{case}/steps", {"step": "reached_patient"}, 404)
    w.post(D, f"/cases/{case}/position", at(0, 0), 404)
    w.steps(case, "started", "AMB-03")
    assert w.events("driver:driver") == heard


def test_each_role_sees_only_what_it_needs(w):
    case = w.case(answer=None, needs=["icu_bed", "other"], other_need="dialysis")
    w.post(R, f"/cases/{case}/answer", {"answer": "declined", "reason": f"{MARK} no beds"})
    w.post(S, f"/cases/{case}/hospital", {"receiving_hospital": "demo-east"})
    w.post(A, f"/cases/{case}/assign", {"ambulance_id": "AMB-02", "basic_reason": f"{MARK} only this one"})
    service, driver = w.get(A, f"/cases/{case}"), w.get("driver2", f"/cases/{case}")
    for seen in (service, driver):
        assert "referral" not in seen and f"{MARK} heart" not in json.dumps(seen) and f"{MARK} note" not in json.dumps(seen) and "senior" not in json.dumps(seen)
    assert MARK not in json.dumps(driver)
    assert "declined" not in w.get("receiver2", f"/cases/{case}")
    assert MARK not in json.dumps(w.events("driver:driver2")) and MARK not in json.dumps(w.events("service"))


def test_the_audit_shows_each_side_its_own(w):
    case = w.case("started")
    assert {e["role"] for e in w.get(R, f"/cases/{case}/audit")["entries"]} == {"receiving_hospital"}
    assert {e["actor"] for e in w.get(D, f"/cases/{case}/audit")["entries"]} == {"driver"}
    assert len({e["role"] for e in w.get(S, f"/cases/{case}/audit")["entries"]}) == 4


def test_the_authority_gets_no_patient_or_medical_detail(w):
    """Every free text carries a marker, and everything the authority can fetch or hear is searched."""
    case = w.case(answer=None, needs=["icu_bed", "ventilator", "other"], other_need=f"{MARK} dialysis", age_group="newborn")
    w.post(R, f"/cases/{case}/answer", {"answer": "accepted_with_limits", "limits": f"{MARK} one bed", "cannot_provide": ["ventilator"]})
    seen = []
    with w.live(P) as ws:
        w.post(A, f"/cases/{case}/assign", {"ambulance_id": "AMB-02", "basic_reason": f"{MARK} only this"})
        w.steps(case, "patient_on_board", "AMB-02")
        w.act(case, "approve_public")
        w.steps(case, "on_the_way", "AMB-02")
        w.drive(case, line(0, 3500, 0, 2500), user="driver2")
        seen += until(ws, "position")  # sent about once a second, so it is waited for here
        w.post(R, f"/cases/{case}/checklist/icu_bed", {"status": "ready", "who": f"{MARK} team"})
        w.post(R, f"/cases/{case}/gate", {"gate": f"{MARK} gate"})
        w.post("driver2", f"/cases/{case}/help", {"kind": "medical"})
        w.post(S, f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": f"{MARK} nearer"})
        alert = w.flow.store.case(case)["alert_id"]
        seen += [w.get(P, "/alerts"), w.get(P, f"/alerts/{alert}"), w.act(case, "approve_public")]
        w.post(S, f"/cases/{case}/cancel", {"reason": f"{MARK} mistake"})
        seen += until(ws, "emergency_ended")
    seen += [w.get(P, "/alerts?open_only=false"), w.get(P, "/events"), w.get(P, "/options")["sample_referrals"]]
    assert any(e["type"] == "position" for e in seen if isinstance(e, dict) and "type" in e)
    assert w.get(P, "/me") == {"username": "authority", "role": "authority", "hospital": None, "ambulance": None}
    text = json.dumps(seen, ensure_ascii=False).lower()
    code = w.flow.store.case(case)["patient_code"]
    for hidden in (MARK, code, case, "demo ", "demo-", "icu", "ventilator", "dialysis", "oxygen", "newborn", "critical", "गंभीर", "heart", "patient", "मरीज़", "hospital"):
        assert hidden.lower() not in text, f"the authority saw {hidden!r}: ...{text[max(text.find(hidden.lower()) - 80, 0):][:200]}"


def test_live_needs_a_good_login(w):
    for first in ({"token": "made-up"}, {}, {"token": None}, [], "x"):
        with pytest.raises(WebSocketDisconnect) as closed, w.client.websocket_connect("/api/live") as ws:
            ws.send_json(first)
            ws.receive_json()
        assert closed.value.code == 1008
    with pytest.raises(WebSocketDisconnect), w.live("operator") as ws:
        ws.receive_json()


def test_live_ends_when_the_login_is_over(w):
    with w.live(S) as ws:
        ws.receive_json()
        w.clock.now += __import__("datetime").timedelta(hours=13)
        with pytest.raises(WebSocketDisconnect):
            until(ws, "never")


def test_live_gives_each_user_only_their_own_cases(w):
    """Two cases at once; everybody is connected; each hears of their own only."""
    names = ["sender", "sender2", "receiver", "receiver2", "driver", "driver3"]
    with w.live("sender") as a, w.live("sender2") as b, w.live("receiver") as c, w.live("receiver2") as d, w.live("driver") as e, w.live("driver3") as f:
        sockets = dict(zip(names, (a, b, c, d, e, f)))
        for ws in sockets.values():
            assert ws.receive_json()["type"] == "hello"
        one = w.case("on_the_way")
        two = w.case("on_the_way", "AMB-03", sender="sender2", receiver="receiver2", receiving_hospital="demo-east")
        w.drive(one, [(0, 3000), (0, 2900)])
        w.drive(two, [(0, 1000), (100, 1000)], user="driver3")
        for case, driver in ((one, "driver"), (two, "driver3")):
            w.post(driver, f"/cases/{case}/steps", {"step": "reached_hospital"})
        for name, ws in sockets.items():
            heard = until(ws, "step_done", step="reached_hospital")
            mine, other = (one, two) if name in ("sender", "receiver", "driver") else (two, one)
            assert mine in json.dumps(heard) and other not in json.dumps(heard), name


OLD = ["GET /incidents", "GET /gates", "GET /ops/trips", "POST /trips", "POST /reports", "GET /trips/x", "POST /incidents/x/status", "POST /gates/x/status"]


@pytest.mark.parametrize("user", ["sender", "dispatcher", "receiver"])
def test_the_new_users_get_nothing_from_the_old_app(w, user):
    bodies = {"POST /trips": {"origin": at(0, 0), "destination": at(500, 0)}, "POST /reports": {**at(0, 0), "type": "accident", "passability": "closed", "stopped_or_passenger": True},
              "POST /incidents/x/status": {"action": "open", "reason": "x", "expected_version": 1}, "POST /gates/x/status": {"state": "open", "reason": "x", "expected_version": 1}}
    for call in OLD:
        method, path = call.split()
        reply = w.client.request(method, path, json=bodies.get(call), headers={"Authorization": f"Bearer {w.token(user)}"})
        assert reply.status_code in (403, 404), f"{call}: {reply.status_code} {reply.text[:200]}"
