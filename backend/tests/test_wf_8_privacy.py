"""Area 8, privacy. Expected results: other/docs/backend_test_plan.md."""
import json
import sqlite3

import pytest

from wf_world import MARK, at, line, w  # noqa: F401

PHONE = "98765 43210"


def tables(w):
    """Everything in the database, by table."""
    db = sqlite3.connect(w.db)
    names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    out = {n: json.dumps(db.execute(f"SELECT * FROM {n}").fetchall(), default=str) for n in names}
    db.close()
    return out


def test_typed_text_is_not_in_the_server_output(w, capfd, caplog):
    case = w.case("on_the_way", needs=["other"], other_need=f"{MARK} dialysis")
    w.act(case, "approve_public")
    w.drive(case, line(0, 3500, 0, 3000))
    w.post("receiver", f"/cases/{case}/gate", {"gate": f"{MARK} gate"})
    w.post("sender", "/cases", w.form(reason=f"{MARK} call {PHONE}"), 422)
    w.post("sender", "/referrals/from-note", {"text": f"{MARK} {PHONE}"})
    w.steps(case, "handover_done")
    w.post("receiver", f"/cases/{case}/not-arrived", {"note": f"{MARK} nobody"})
    w.post("sender", f"/cases/{case}/cancel", {"reason": f"{MARK} mistake"})
    said = "".join(capfd.readouterr()) + caplog.text
    assert MARK not in said and PHONE not in said


@pytest.mark.parametrize("broken", ["save", "events", "case"])
def test_nor_when_the_server_fails_inside(w, monkeypatch, capfd, caplog, broken):
    case = w.case("assigned")

    def fail(*a, **k):
        raise RuntimeError(f"{MARK} {PHONE}")

    calls = [("sender", "/cases", w.form()), ("receiver", f"/cases/{case}/gate", {"gate": f"{MARK} gate"}), ("sender", f"/cases/{case}/cancel", {"reason": MARK})]
    [w.token(u) for u, _, _ in calls]
    monkeypatch.setattr(w.flow.store, broken, fail)
    for user, path, body in calls:
        reply = w.raw(user, "POST", path, body)
        assert reply.status_code in (200, 201, 500)  # with only `events` broken these still work, and show the user their own case
        assert reply.status_code < 300 or MARK not in reply.text and PHONE not in reply.text
    if broken == "events":
        with pytest.raises(Exception), w.live("sender", after=0) as ws:
            ws.receive_json(), ws.receive_json()
    monkeypatch.setattr(w.flow, "tick", fail)
    monkeypatch.setattr("workflow.time.sleep", lambda s: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        w.flow.run()
    said = "".join(capfd.readouterr()) + caplog.text
    assert "RuntimeError" in said and MARK not in said and PHONE not in said


@pytest.mark.parametrize("path, body", [
    ("/cases", {"note": MARK * 100}), ("/cases", {"reason": MARK * 100}), ("/cases", {"priority": MARK}), ("/cases", {"patient_name": MARK}), ("/cases", {MARK: "x"}),
    ("/cases", {"needs": [MARK]}), ("/cases", {"note": f"{MARK} {PHONE}"}), ("/cases", {"receiving_hospital": MARK}), ("/referrals/from-note", {"text": MARK * 300})])
def test_an_error_does_not_repeat_what_was_typed(w, path, body):
    reply = w.raw("sender", "POST", path, w.form(reason="x", note="x", contact_person="x") | body if path == "/cases" else body)
    assert reply.status_code == 422 and MARK not in reply.text and PHONE not in reply.text, reply.text


@pytest.mark.parametrize("text", [
    PHONE, "9876543210", "+91 98765-43210", "call ९८७६५४३२१०", "a@b.in", "name: Ram", "patient name is Ram", "नाम राम है", "naam Ram", "s/o Ram", "Aadhaar 1234 5678 9012",
    "H.No. 12", "address below", "पता: गली 4", "98765/43210", "011-26-58-8500", "(011) 26-58-8500", "011 26/05/8500", "26-05-8500"])
@pytest.mark.parametrize("field", ["reason", "note", "contact_person", "other_need"])
def test_personal_details_are_refused_in_the_form(w, text, field):
    w.post("sender", "/cases", w.form(needs=["other"], other_need="dialysis") | {field: text}, 422)
    assert w.get("sender", "/cases")["cases"] == []


def test_personal_details_are_refused_everywhere_else(w):
    case = w.case("on_the_way", answer=None)
    for user, path, body in (
            ("receiver", "answer", {"answer": "declined", "reason": PHONE}), ("receiver", "answer", {"answer": "accepted_with_limits", "limits": PHONE}),
            ("sender", "hospital", {"receiving_hospital": "demo-east", "reason": PHONE}), ("sender", "cancel", {"reason": PHONE}),
            ("dispatcher", "assign", {"ambulance_id": "AMB-03", "reason": PHONE}), ("dispatcher", "assign", {"ambulance_id": "AMB-02", "reason": "x", "basic_reason": PHONE})):
        w.post(user, f"/cases/{case}/{path}", body, 422)
    w.post("receiver", f"/cases/{case}/answer", {"answer": "accepted"})
    w.post("receiver", f"/cases/{case}/checklist/oxygen", {"status": "ready", "who": PHONE}, 422)
    w.post("receiver", f"/cases/{case}/gate", {"gate": PHONE}, 422)
    w.steps(case, "handover_done")
    w.post("receiver", f"/cases/{case}/not-arrived", {"note": PHONE}, 422)
    assert PHONE not in json.dumps(tables(w))


@pytest.mark.parametrize("text", ["BP 120/80, pulse 98", "pain since 27-12-2026", "SpO2 92%, sugar 240", "on oxygen 4 L, w/o ventilator", "GCS 15/15 at 10:30", "MI on 3/11/25, stent 2026-01-15"])
def test_ordinary_medical_words_are_not_refused(w, text):
    w.post("sender", "/cases", w.form(reason=text), 201)


def test_links_hold_only_the_hospitals_place(w):
    case = w.case("on_the_way")
    code = w.flow.store.case(case)["patient_code"]
    link = w.get("driver", f"/cases/{case}/navigation")
    assert link["google_maps_url"] == "https://www.google.com/maps/dir/?api=1&destination=28.5355%2C77.209&travelmode=driving&dir_action=navigate"
    assert MARK not in json.dumps(link) and code not in link["google_maps_url"] and case not in link["google_maps_url"]


@pytest.mark.parametrize("how", ["handover", "cancel", "replace"])
def test_no_track_is_left(w, how):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, line(0, 3500, 0, 1000))
    alert = w.flow.store.case(case)["alert_id"]
    assert w.flow.store.track_size(case) > 30 and len(w.flow.store.alert(alert)["warned"]) > 5
    if how == "handover":
        w.steps(case, "reached_hospital")
        assert w.get("sender", f"/cases/{case}")["position"] is not None
        w.steps(case, "handover_done")
    elif how == "cancel":
        w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"})
    else:
        w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-03", "reason": "breakdown"})
    assert w.flow.store.track_size(case) == 0
    left = json.dumps(tables(w))
    assert "public_alert_moved" not in left, "the places on the way tell the route"
    assert w.flow.store.alert(alert)["warned"] == []
    assert w.get("sender", f"/cases/{case}")["position"] is None
    w.raw("driver", "POST", f"/cases/{case}/position", at(0, 900))
    assert w.flow.store.track_size(case) == 0, "a late position was kept"


def test_the_training_times_hold_no_text_and_no_code(w):
    case = w.case("handover_done")
    w.post("receiver", f"/cases/{case}/received")
    row, stored = json.dumps(w.flow.store.step_times()), w.flow.store.case(case)
    assert row != "[]"
    for hidden in (MARK, case, stored["patient_code"], '"sender"', '"driver"', "2026-12-28"):
        assert hidden not in row


def test_the_address_of_a_call_never_holds_the_login():
    from wf_world import ROOT
    code = (ROOT / "src" / "workflow_api.py").read_text(encoding="utf-8")
    assert "token: str = Query" not in code and "query_params" not in code
