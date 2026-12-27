"""The hospital has confirmed the patient, but the driver never taps "Handover done". Expected results, written first:
the driver is reminded after 5 minutes, the ambulance service is told after 10 and may free the ambulance with a reason,
nothing frees it by itself, the raw track goes at the hospital's tap, and the waiting is not counted as transfer time."""
import json

import pytest

from test_wf_3_same_moment import together
from wf_world import MARK, World, line, w  # noqa: F401

REMINDER, TOLD, FREED = "driver_handover_reminder", "ambulance_still_busy", "ambulance_freed"
WHY = {"reason": f"{MARK} crew called, they are done"}


def confirmed(w, amb="AMB-01"):
    case = w.case("on_the_way", amb)
    w.drive(case, line(0, 3500, 0, 3000), user=w.driver(amb))
    w.steps(case, "reached_hospital", amb)
    w.tick(60)
    assert w.post("receiver", f"/cases/{case}/received")["status"] == "open"
    return case


def busy(w, amb="AMB-01"):
    return not next(a for a in w.get("dispatcher", "/ambulances")["ambulances"] if a["id"] == amb)["free"]


def test_reminder_then_the_service_then_nothing_by_itself(w):
    case = confirmed(w)
    w.tick(299, 1)
    assert w.events("driver:driver", REMINDER) == []
    w.tick(2, 1)
    assert len(w.events("driver:driver", REMINDER)) == 1 and w.events("service", TOLD) == []
    w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY, 409)
    assert w.get("dispatcher", f"/cases/{case}")["next_action"] is None
    w.tick(300, 1)
    told = w.events("service", TOLD)
    assert len(told) == 1 and told[0]["urgent"] and told[0]["data"] == {"ambulance_id": "AMB-01", "minutes": 10}
    assert w.get("dispatcher", f"/cases/{case}")["next_action"] == "free_ambulance"
    w.tick(10 * 3600, 600)
    assert busy(w) and w.get("sender", f"/cases/{case}")["status"] == "open", "it must never be freed by itself"
    assert len(w.events("driver:driver", REMINDER)) == len(w.events("service", TOLD)) == 1


def test_freed_with_a_reason_and_who_did_it(w):
    case = confirmed(w)
    w.tick(601, 1)
    for bad in ({}, {"reason": " "}, {"reason": "call 98765 43210"}, {"reason": "x" * 301}):
        w.post("dispatcher", f"/cases/{case}/free-ambulance", bad, 422)
    assert busy(w)
    seen = w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY)
    assert seen["status"] == "closed" and seen["confirmation"]["state"] == "confirmed" and seen["confirmation"]["driver_at"] is None
    assert seen["release"]["freed_by"] == "dispatcher" and seen["release"]["reason"] == WHY["reason"] and seen["release"]["freed_at"]
    row = [a for a in w.get("sender", f"/cases/{case}/audit")["entries"] if a["action"] == "ambulance_freed"]
    assert [(a["actor"], a["role"], a["reason"]) for a in row] == [("dispatcher", "ambulance_service", WHY["reason"])]
    assert not busy(w)
    for box in ("driver:driver", "service"):
        assert len(w.events(box, FREED)) == 1 and len(w.events(box, "case_closed")) == 1
    for user in ("driver", "receiver"):
        assert MARK not in json.dumps(w.get(user, f"/cases/{case}")["release"]) and "freed_by" not in w.get(user, f"/cases/{case}")["release"]
    before = w.saved(case)
    w.post("dispatcher", f"/cases/{case}/free-ambulance", {"reason": "again"})
    w.post("driver", f"/cases/{case}/steps", {"step": "handover_done"}, 409)
    assert w.saved(case) == before
    # the ambulance takes the next job, and starts from that hospital
    place = next(a for a in w.get("dispatcher", "/ambulances")["ambulances"] if a["id"] == "AMB-01")
    assert (place["lat"], place["lon"]) == (28.5355, 77.209)
    w.case("started")


def test_the_driver_taps_in_time_or_late(w):
    for wait, reminded, told in ((100, 0, 0), (400, 1, 0), (900, 1, 1)):
        a, b = len(w.events("driver:driver", REMINDER)), len(w.events("service", TOLD))
        case = confirmed(w)
        w.tick(wait, 1)
        w.steps(case, "handover_done")
        seen = w.get("dispatcher", f"/cases/{case}")
        assert seen["status"] == "closed" and seen["next_action"] is None and not busy(w)
        w.tick(900, 10)
        assert (len(w.events("driver:driver", REMINDER)) - a, len(w.events("service", TOLD)) - b) == (reminded, told)
        w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY, 409)


@pytest.mark.parametrize("upto", ["on_the_way", "reached_hospital", "handover_done"])
def test_not_before_the_hospital_has_confirmed(w, upto):
    case = w.case(upto)
    w.tick(1200, 10)
    w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY, 409)
    assert w.events("driver:driver", REMINDER) == [] and w.events("service", TOLD) == []


def test_the_raw_track_goes_when_the_hospital_confirms(w):
    case = w.case("on_the_way")
    w.drive(case, line(0, 3500, 0, 3000))
    w.steps(case, "reached_hospital")
    assert w.flow.store.track_size(case) > 5
    w.post("receiver", f"/cases/{case}/received")
    assert w.flow.store.track_size(case) == 0
    for user in ("sender", "dispatcher", "driver", "receiver"):
        seen = w.get(user, f"/cases/{case}")
        assert seen["position"] is None and seen["eta"] is None
    assert w.get("receiver", f"/cases/{case}")["next_action"] is None, "the hospital has nothing left to do"


@pytest.mark.parametrize("how", ["freed", "late tap"])
def test_the_waiting_is_not_transfer_time(w, how):
    """The patient was handed over 1 minute after the arrival; the 30 minutes until the ambulance is free are shown apart."""
    case = confirmed(w)
    w.tick(1800, 10)
    if how == "freed":
        w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY)
    else:
        w.steps(case, "handover_done")
    seen = w.get("sender", f"/cases/{case}/timeline")
    assert seen["minutes"]["handover"] == 1.0 and 30 <= seen["minutes"]["driver_finishes"] < 30.1
    assert seen["total_minutes"] < 3 and seen["slowest"] != "driver_finishes" and "hospital_confirms" not in seen["minutes"]
    mean = w.get("sender", "/times")["simulated"]
    assert mean["average_minutes"]["total"] == seen["total_minutes"] and mean["slowest"] != "driver_finishes"
    kept = w.flow.store.step_times()[0]["minutes"]
    assert kept["total"] == seen["total_minutes"] and kept["handover"] == 1.0


def test_the_usual_order_counts_as_before(w):
    case = w.case("handover_done")
    w.tick(120)
    w.post("receiver", f"/cases/{case}/received")
    minutes = w.get("sender", f"/cases/{case}/timeline")["minutes"]
    assert minutes["hospital_confirms"] == 2.0 and "driver_finishes" not in minutes


@pytest.mark.parametrize("away", [400, 3600])
def test_after_a_restart_nothing_is_lost_or_sent_twice(w, away):
    case = confirmed(w)
    w.restart(away)
    w.tick(3, 1)
    assert len(w.events("driver:driver", REMINDER)) == 1 and len(w.events("service", TOLD)) == (away == 3600)
    w.restart(700)
    w.tick(3, 1)
    assert len(w.events("driver:driver", REMINDER)) == len(w.events("service", TOLD)) == 1 and busy(w)
    w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY)
    assert not busy(w)


@pytest.mark.parametrize("round", range(8))
def test_freed_while_the_driver_taps(w, round):
    case = confirmed(w)
    w.tick(601, 1)
    codes = together(w, ("dispatcher", f"/cases/{case}/free-ambulance", WHY), ("driver", f"/cases/{case}/steps", {"step": "handover_done"}))
    assert sorted(codes) == [200, 409]
    assert w.get("sender", f"/cases/{case}")["status"] == "closed" and len(w.events("service", "case_closed")) == 1 and not busy(w)


def test_a_case_from_before_this_version_still_works(w):
    """Cases already in the database do not have the new field."""
    case = confirmed(w)
    kept = w.flow.store.case(case)
    kept.pop("release")
    w.flow.store.save(kept)
    w.restart()
    w.tick(601, 1)
    assert w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY)["status"] == "closed"


def test_the_times_are_settings(tmp_path, monkeypatch):
    import api_service
    from wf_world import quick_scrypt

    monkeypatch.setattr(api_service, "scrypt", quick_scrypt)
    w = World(tmp_path, rules={"driver_remind_s": 20, "driver_late_s": 40})
    case = confirmed(w)
    w.tick(41, 1)
    assert w.events("service", TOLD) and w.post("dispatcher", f"/cases/{case}/free-ambulance", WHY)["status"] == "closed"
    options = w.get("dispatcher", "/options")
    assert (options["driver_remind_s"], options["driver_late_s"]) == (20, 40)
    w.flow.store.db.close()


def test_a_received_patient_cannot_be_cancelled(w):
    """Cancelling would free the ambulance at once, and record a transfer that took place as cancelled."""
    case = confirmed(w)
    w.post("sender", f"/cases/{case}/cancel", {"reason": "crew is slow"}, 409)
    assert busy(w) and w.get("sender", f"/cases/{case}")["status"] == "open"


def test_a_simulated_drive_still_ends_by_itself(w):
    case = confirmed(w)
    w.flow.sims[case] = {"speed": 1, "auto": True, "path": None, "gone": 0.0, "at": 0.0, "waited": 30.0}
    w.flow._drive(case)
    assert w.get("sender", f"/cases/{case}")["status"] == "closed" and w.flow.store.track_size(case) == 0
