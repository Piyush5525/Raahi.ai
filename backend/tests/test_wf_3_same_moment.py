"""Area 3, two people at the same moment. Each race is run many times. Expected results: other/docs/backend_test_plan.md."""
import json
import threading

import pytest

from wf_world import STEPS, w  # noqa: F401

ROUNDS = 12


def together(w, *calls):
    """calls: (user, path, body), all sent at the same moment. Returns the status codes."""
    for user, _, _ in calls:
        w.token(user)
    gate, out = threading.Barrier(len(calls)), [None] * len(calls)

    def send(n, user, path, body):
        gate.wait()
        out[n] = w.raw(user, "POST", path, body).status_code

    threads = [threading.Thread(target=send, args=(n, *c)) for n, c in enumerate(calls)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert 500 not in out and None not in out, out
    return out


def actions(w, case):
    return [a["action"] for a in w.flow.store.audit(case)]


@pytest.mark.parametrize("round", range(ROUNDS))
def test_two_dispatchers_give_one_ambulance_to_two_cases(w, round):
    one, two = w.case(), w.case(receiving_hospital="demo-east", receiver="receiver2")
    codes = together(w, *[("dispatcher", f"/cases/{c}/assign", {"ambulance_id": "AMB-01"}) for c in (one, two)])
    assert sorted(codes) == [200, 409]
    assert sum(bool(w.flow.store.case(c)["ambulance"]) for c in (one, two)) == 1
    assert len(w.events("driver:driver", "job_assigned")) == 1


@pytest.mark.parametrize("round", range(ROUNDS))
def test_two_dispatchers_give_two_ambulances_to_one_case(w, round):
    case = w.case()
    codes = together(w, *[("dispatcher", f"/cases/{case}/assign", {"ambulance_id": a}) for a in ("AMB-01", "AMB-03")])
    assert sorted(codes) == [200, 422]  # the second one must say why it replaces the first
    assert sum(not a["free"] for a in w.get("dispatcher", "/ambulances")["ambulances"]) == 1


@pytest.mark.parametrize("round", range(ROUNDS))
def test_the_hospital_declines_while_the_ambulance_leaves(w, round):
    case = w.case("patient_on_board")
    w.act(case, "approve_public")
    decline, leave = together(w, ("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"}),
                              ("driver", f"/cases/{case}/steps", {"step": "on_the_way"}))
    assert decline == 200 and leave in (200, 409)
    now = w.get("driver", f"/cases/{case}")
    assert now["driver_step"] == ("on_the_way" if leave == 200 else "patient_on_board") and now["next_action"] == "wait_for_hospital"
    assert w.alert(case)["public_approval"]["state"] == "needs_approval"
    kinds = [e["type"] for e in w.events("driver:driver")]
    assert kinds.count("hospital_declined") == 1 and ("ambulance_left" in [e["type"] for e in w.events("sending:demo-north")]) == (leave == 200)


@pytest.mark.parametrize("round", range(ROUNDS))
@pytest.mark.parametrize("step", ["started", "reached_hospital", "handover_done"])
def test_the_sender_cancels_while_the_driver_taps(w, step, round):
    before = STEPS[STEPS.index(step) - 1]
    case = w.case(before)
    cancel, tap = together(w, ("sender", f"/cases/{case}/cancel", {"reason": "sent twice"}), ("driver", f"/cases/{case}/steps", {"step": step}))
    stored = w.flow.store.case(case)
    assert (cancel, tap) in ((200, 200), (200, 409)) or step == "handover_done" and (cancel, tap) == (409, 200)
    assert stored["status"] == ("cancelled" if cancel == 200 else "waiting_for_confirmation")
    assert stored["driver_step"] == (step if tap == 200 else before)
    assert actions(w, case).count("cancelled") == (cancel == 200) and actions(w, case).count(step) == (tap == 200)
    assert w.flow.store.track_size(case) == 0 and w.get("dispatcher", "/ambulances")["ambulances"][0]["free"]


@pytest.mark.parametrize("round", range(ROUNDS))
def test_two_people_edit_one_checklist_item(w, round):
    case = w.case()
    path = f"/cases/{case}/checklist/icu_bed"
    assert together(w, ("receiver", path, {"status": "ready", "who": "team one"}), ("receiver", path, {"status": "arranging", "who": "team two"})) == [200, 200]
    item = next(i for i in w.get("receiver", f"/cases/{case}")["checklist"] if i["id"] == "icu_bed")
    assert (item["status"], item["who"]) in (("ready", "team one"), ("arranging", "team two")), "a mix of both"
    assert sorted(a for a in actions(w, case) if a.startswith("checklist")) == ["checklist_arranging", "checklist_ready"]


@pytest.mark.parametrize("round", range(ROUNDS))
def test_two_people_edit_two_checklist_items(w, round):
    case = w.case()
    assert together(w, *[("receiver", f"/cases/{case}/checklist/{i}", {"status": "ready", "who": "team"}) for i in ("icu_bed", "oxygen")],
                    ("receiver", f"/cases/{case}/gate", {"gate": "Gate 9"})) == [200] * 3
    assert w.get("receiver", f"/cases/{case}")["readiness"]["ready"] is True


@pytest.mark.parametrize("round", range(ROUNDS))
def test_one_tap_sent_five_times_at_once(w, round):
    case = w.case("reached_hospital")
    assert together(w, *[("driver", f"/cases/{case}/steps", {"step": "handover_done"})] * 5) == [200] * 5
    assert together(w, *[("receiver", f"/cases/{case}/received", {})] * 5) == [200] * 5
    assert actions(w, case).count("handover_done") == actions(w, case).count("patient_received") == 1
    assert len(w.events("sending:demo-north", "case_closed")) == 1


def test_the_same_form_five_times_at_once(w):
    assert together(w, *[("sender", "/cases", w.form(request_id="abcdefgh-9"))] * 5) == [201] * 5
    assert len(w.get("sender", "/cases")["cases"]) == 1


@pytest.mark.parametrize("round", range(ROUNDS))
def test_the_clock_and_a_tap_at_once(w, round):
    """The case is due to close unconfirmed at the very moment the hospital confirms."""
    case = w.case("handover_done")
    w.tick(1790, 60)
    w.clock.now += __import__("datetime").timedelta(seconds=20)
    clock = threading.Thread(target=w.flow.tick)
    clock.start()
    w.post("receiver", f"/cases/{case}/received")
    clock.join(30)
    c = w.flow.store.case(case)
    assert (c["status"], c["confirmation"]["state"]) in (("closed", "confirmed"), ("closed_unconfirmed", "confirmed_late"))
    ends = [e["type"] for e in w.events("sending:demo-north") if e["type"].startswith("case_closed")]
    assert len(ends) == 1, json.dumps(ends)
