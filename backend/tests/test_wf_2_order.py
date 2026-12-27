"""Area 2, order. Expected results: other/docs/backend_test_plan.md."""
import pytest

from wf_world import STEPS, at, w  # noqa: F401

BOXES = ("sending:demo-north", "receiving:demo-south", "receiving:demo-east", "service", "driver:driver", "authority")


def heard(w):
    return {b: len(w.events(b)) for b in BOXES}


def count(w, kind):
    return w.flow.store._run("SELECT COUNT(*) AS n FROM wf_events WHERE json_extract(data,'$.type')=?", kind)[0]["n"]


# ---- the driver's steps --------------------------------------------------------

@pytest.mark.parametrize("done", range(8))
def test_every_step_from_every_state(w, done):
    """done: how many steps are done. Earlier ones: repeated, nothing saved. The next: accepted. Later ones: 409."""
    case = w.case(STEPS[done - 1] if done else "assigned")
    for n, step in enumerate(STEPS):
        if n == done:
            continue
        before = w.saved(case)
        reply = w.raw("driver", "POST", f"/cases/{case}/steps", {"step": step})
        if n < done:
            assert reply.status_code == 200 and reply.json()["repeated"] is True, step
        else:
            assert reply.status_code == 409 and reply.json()["detail"]["next_step"] == STEPS[done], step
        assert w.saved(case) == before, f"{step} changed something"
    if done < 7:
        said = w.post("driver", f"/cases/{case}/steps", {"step": STEPS[done]})
        assert said["repeated"] is False and said["driver_step"] == STEPS[done]


def test_a_step_before_an_ambulance_is_assigned_does_not_exist(w):
    case = w.case()
    w.post("driver", f"/cases/{case}/steps", {"step": "accepted"}, 404)


def test_steps_after_the_end_are_refused(w):
    case = w.case("started")
    w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"})
    before = w.saved(case)
    w.post("driver", f"/cases/{case}/steps", {"step": "reached_patient"}, 409)
    w.post("driver", f"/cases/{case}/position", at(0, 0), 409)
    w.post("driver", f"/cases/{case}/help", None, 409)
    assert w.saved(case) == before


def test_the_times_are_when_the_driver_tapped(w):
    case = w.case("assigned")
    expected = []
    for step in STEPS:
        w.tick(61)
        w.post("driver", f"/cases/{case}/steps", {"step": step})
        expected.append((step, w.clock.now.isoformat()))
        w.tick(5)
        w.post("driver", f"/cases/{case}/steps", {"step": step})  # tapped again: the first time stays
    line = w.get("sender", f"/cases/{case}/timeline")
    assert [(s["step"], s["at"]) for s in line["steps"] if s["step"] in STEPS] == expected
    assert line["minutes"]["travel_to_hospital"] == 1.1


# ---- the hospital's answer ----------------------------------------------------------

@pytest.mark.parametrize("answer", [{"answer": "accepted"}, {"answer": "accepted_with_limits", "limits": "one bed", "cannot_provide": ["oxygen"]},
                                    {"answer": "declined", "reason": "full"}])
def test_the_same_answer_twice_is_one_answer(w, answer):
    case = w.case("assigned", answer=None)
    first = w.post("receiver", f"/cases/{case}/answer", answer)
    before = w.saved(case)
    assert w.post("receiver", f"/cases/{case}/answer", answer) == first
    assert w.saved(case) == before


def test_accept_then_decline_then_the_first_hospital_is_out(w):
    case = w.case("accepted")
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "power cut"})
    w.post("receiver", f"/cases/{case}/answer", {"answer": "accepted"}, 404)
    assert w.get("sender", f"/cases/{case}")["next_action"] == "choose_another_hospital"


def test_an_answer_needs_its_reason(w):
    case = w.case(answer=None)
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined"}, 422)
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "   "}, 422)
    w.post("receiver", f"/cases/{case}/answer", {"answer": "accepted_with_limits"}, 422)


@pytest.mark.parametrize("step", ["reached_hospital", "handover_done"])
def test_an_answer_after_arrival_is_too_late(w, step):
    case = w.case(step, answer=None)
    before = w.saved(case)
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"}, 409)
    assert w.saved(case) == before


def test_the_driver_cannot_leave_for_or_arrive_at_a_hospital_that_declined(w):
    case = w.case("patient_on_board")
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})
    assert w.get("driver", f"/cases/{case}")["next_action"] == "wait_for_hospital"
    w.post("driver", f"/cases/{case}/steps", {"step": "on_the_way"}, 409)
    w.get("driver", f"/cases/{case}/navigation", 409)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east"})
    w.post("driver", f"/cases/{case}/steps", {"step": "on_the_way"})
    w.post("receiver2", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})  # declined on the way
    assert w.get("driver", f"/cases/{case}")["next_action"] == "wait_for_hospital"
    w.post("driver", f"/cases/{case}/steps", {"step": "reached_hospital"}, 409)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-southeast"})
    w.post("driver", f"/cases/{case}/steps", {"step": "reached_hospital"})


# ---- change of hospital ----------------------------------------------------------------

def test_change_of_hospital(w):
    case = w.case("assigned")
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east"}, 422)  # not declined: a reason is needed
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-north", "reason": "x"}, 422)  # its own
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "nowhere", "reason": "x"}, 422)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    before = w.saved(case)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    assert w.saved(case) == before
    w.post("receiver2", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "ask again"}, 409)  # it has declined
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-south"})  # the first one never declined
    assert w.get("sender", f"/cases/{case}")["hospital_answer"]["state"] == "waiting"


def test_change_of_hospital_is_too_late_after_arrival(w):
    case = w.case("reached_hospital")
    before = w.saved(case)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"}, 409)
    assert w.saved(case) == before


def test_a_new_hospital_also_hears_that_a_basic_ambulance_is_coming(w):
    case = w.case("started", "AMB-02")
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    told = w.events("receiving:demo-east", "basic_ambulance_assigned")
    assert len(told) == 1 and "monitor" in told[0]["data"]["missing_equipment"]
    assert len(w.events("sending:demo-north", "basic_ambulance_assigned")) == 1, "the sender knew it already"


def test_the_checklist_starts_again_at_a_new_hospital(w):
    case = w.case()
    w.post("receiver", f"/cases/{case}/checklist/icu_bed", {"status": "ready", "who": "team"})
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east", "reason": "nearer"})
    assert {i["status"] for i in w.get("receiver2", f"/cases/{case}")["checklist"]} == {"not_started"}


# ---- cancel ---------------------------------------------------------------------------------

@pytest.mark.parametrize("step", [None, "assigned", *STEPS[:6]])
def test_cancel_at_every_point(w, step):
    case = w.case(step)
    w.post("sender", f"/cases/{case}/cancel", {"reason": " "}, 422)
    assert w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"})["status"] == "cancelled"
    before, now = w.saved(case), heard(w)
    w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"}, 409)
    assert w.saved(case) == before and heard(w) == now
    assert all(a["free"] for a in w.get("dispatcher", "/ambulances")["ambulances"])
    assert count(w, "case_cancelled") == 1
    w.tick(4000, 60)
    assert heard(w) == now, "a cancelled case still sends reminders"


def test_cancel_after_the_handover_is_refused(w):
    case = w.case("handover_done")
    w.post("sender", f"/cases/{case}/cancel", {"reason": "sent twice"}, 409)


# ---- handover -------------------------------------------------------------------------------

def test_two_taps_close_the_case_once(w):
    case = w.case("reached_hospital")
    w.post("receiver", f"/cases/{case}/not-arrived", None, 409)  # nothing was reported yet
    w.steps(case, "handover_done")
    assert w.get("sender", f"/cases/{case}")["status"] == "waiting_for_confirmation"
    first = w.post("receiver", f"/cases/{case}/received")
    before = w.saved(case)
    assert w.post("receiver", f"/cases/{case}/received") == first and first["status"] == "closed"
    w.post("receiver", f"/cases/{case}/not-arrived", None, 409)
    assert w.saved(case) == before
    assert count(w, "case_closed") == count(w, "patient_received") == 1


def test_the_hospital_may_be_quicker_than_the_driver_but_not_before_arrival(w):
    case = w.case("on_the_way")
    w.post("receiver", f"/cases/{case}/received", None, 409)
    w.steps(case, "reached_hospital")
    assert w.post("receiver", f"/cases/{case}/received")["status"] == "open"
    w.steps(case, "handover_done")
    assert w.get("sender", f"/cases/{case}")["status"] == "closed" and count(w, "case_closed") == 1
    assert count(w, "handover_reminder") == 0


def test_reminders_then_closed_then_confirmed_late(w):
    case = w.case("handover_done")
    w.tick(299, 1)
    assert count(w, "handover_reminder") == 0
    w.tick(2, 1)
    assert count(w, "handover_reminder") == 1
    w.tick(1490, 1)
    assert count(w, "handover_reminder") == 5 and count(w, "case_closed_unconfirmed") == 0
    w.tick(20, 1)
    seen = w.get("receiver", f"/cases/{case}")
    assert (seen["status"], seen["confirmation"]["state"]) == ("closed_unconfirmed", "not_confirmed")
    closed_at = seen["closed_at"]
    w.tick(7200, 60)
    assert count(w, "case_closed_unconfirmed") == 1 and count(w, "handover_reminder") == 5
    late = w.post("receiver", f"/cases/{case}/received")
    assert (late["status"], late["confirmation"]["state"], late["closed_at"]) == ("closed_unconfirmed", "confirmed_late", closed_at)
    before = w.saved(case)
    w.post("receiver", f"/cases/{case}/received")
    w.post("receiver", f"/cases/{case}/not-arrived", None, 409)
    assert w.saved(case) == before


@pytest.mark.parametrize("late", [False, True])
def test_not_arrived_keeps_or_opens_the_case(w, late):
    case = w.case("handover_done")
    if late:
        w.tick(1900, 60)
        assert w.get("sender", f"/cases/{case}")["status"] == "closed_unconfirmed"
    said = w.post("receiver", f"/cases/{case}/not-arrived", {"note": "nobody at the gate"})
    assert said["status"] == "waiting_for_confirmation" and said["closed_at"] is None
    before = w.saved(case)
    w.post("receiver", f"/cases/{case}/not-arrived", {"note": "still nobody"})
    assert w.saved(case) == before
    for box in ("service", "sending:demo-north"):
        assert len(w.events(box, "patient_not_arrived")) == 1
    w.tick(9000, 60)
    assert w.get("sender", f"/cases/{case}")["status"] == "waiting_for_confirmation", "it must not close by itself"
    assert w.post("receiver", f"/cases/{case}/received")["status"] == "closed"


def test_not_arrived_can_be_ended_by_the_sender(w):
    case = w.case("handover_done")
    w.post("receiver", f"/cases/{case}/not-arrived")
    assert w.post("sender", f"/cases/{case}/cancel", {"reason": "found elsewhere"})["status"] == "cancelled"


# ---- ambulance ----------------------------------------------------------------------------------

def test_replacing_an_ambulance_starts_the_steps_again(w):
    case = w.case("reached_patient")
    w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-03"}, 422)  # a reason is needed
    w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-03", "reason": "breakdown"})
    before = w.saved(case)
    w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-03", "reason": "breakdown"})
    assert w.saved(case) == before
    assert w.get("driver3", f"/cases/{case}")["next_step"] == "accepted"
    assert {a["id"]: a["free"] for a in w.get("dispatcher", "/ambulances")["ambulances"]}["AMB-01"]
    w.steps(case, "reached_hospital", "AMB-03")
    w.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": "AMB-01", "reason": "late"}, 409)


def test_small_taps_twice_are_told_once(w):
    case = w.case("started")
    for _ in range(2):
        w.post("driver", f"/cases/{case}/help", {"kind": "blocked"})
        w.post("driver", f"/cases/{case}/equipment-check", {"items": {"oxygen": True}})
        w.post("receiver", f"/cases/{case}/checklist/oxygen", {"status": "ready", "who": "team"})
        w.post("receiver", f"/cases/{case}/gate", {"gate": "Gate 9"})
    for _ in range(2):
        w.post("dispatcher", f"/cases/{case}/help/seen")
    assert [count(w, k) for k in ("help_needed", "help_seen", "equipment_warning", "readiness_changed")] == [1, 1, 1, 2]


def test_the_form_sent_twice_makes_one_case(w):
    form = w.form(request_id="abcdefgh-1")
    one, two = w.post("sender", "/cases", form, 201), w.post("sender", "/cases", form, 201)
    assert one["id"] == two["id"] and count(w, "referral_received") == 1
