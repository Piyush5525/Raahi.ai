"""Area 6, a user goes offline and comes back. Expected results: other/docs/backend_test_plan.md."""
import pytest

from wf_world import line, until, w  # noqa: F401


def test_missed_events_come_once_in_order_and_are_marked(w):
    case = w.case("assigned")
    with w.live("receiver") as ws:
        last = until(ws, "hello")[-1]["last_id"]
        w.steps(case, "accepted")
        heard = until(ws, "step_done")
        assert all(not e.get("missed") for e in heard if "id" in e)
        last = max(e["id"] for e in heard if "id" in e)
    w.steps(case, "reached_hospital")  # offline
    with w.live("receiver", after=last) as ws:
        hello, *back = until(ws, "ambulance_arrived")
        missed = [e for e in back if "id" in e]
        expected = [e["id"] for e in w.events("receiving:demo-south") if e["id"] > last]
        assert [e["id"] for e in missed] == expected and all(e["missed"] is True for e in missed)
        assert hello["last_id"] == expected[-1]
        w.steps(case, "handover_done")
        new = until(ws, "step_done", step="handover_done")[-1]
        assert not new.get("missed"), "this one happened now"
    assert w.get("receiver", f"/cases/{case}")["next_action"] == "confirm_received"


def test_connecting_for_the_first_time_repeats_nothing(w):
    case = w.case("started")
    with w.live("driver") as ws:
        assert ws.receive_json()["type"] == "hello"
        w.steps(case, "reached_patient")
        first = until(ws, "step_done")
        assert [e["data"]["step"] for e in first if e["type"] == "step_done"] == ["reached_patient"]


def test_coming_back_when_nothing_happened(w):
    case = w.case("started")
    last = w.get("driver", "/events")["last_id"]
    with w.live("driver", after=last) as ws:
        ws.receive_json()
        w.steps(case, "reached_patient")
        assert [e["id"] for e in until(ws, "step_done") if "id" in e] == [last + 1]


@pytest.mark.parametrize("after", [10 ** 6, 10 ** 30, -5, "7", True, 3.7])
def test_a_strange_last_id_does_no_harm(w, after):
    """Such as after the demo database was made new: the screen's number is higher than any here."""
    case = w.case("started")
    with w.live("driver", after=after) as ws:
        assert ws.receive_json()["type"] == "hello"
        w.steps(case, "reached_patient")
        assert until(ws, "step_done", step="reached_patient")


@pytest.mark.parametrize("after", ["abc", [1], {}])
def test_a_last_id_that_is_no_number_is_refused(w, after):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect) as closed, w.live("driver", after=after) as ws:
        ws.receive_json()
        ws.receive_json()
    assert closed.value.code == 1008


def test_over_200_missed_events_all_come(w):
    case = w.case("started")
    start = w.get("dispatcher", "/events")["last_id"]
    for k in range(120):
        w.post("driver", f"/cases/{case}/help", {"kind": ("medical", "blocked")[k % 2]})
        w.post("dispatcher", f"/cases/{case}/help/seen")
        w.post("driver", f"/cases/{case}/equipment-check", {"items": {"oxygen": bool(k % 2)}})
    wanted = [e["id"] for e in w.events("service") if e["id"] > start]
    assert len(wanted) == 240
    with w.live("dispatcher", after=start) as ws:
        got = []
        while len(got) < 240:
            e = ws.receive_json()
            got += [e["id"]] if "id" in e else []
    assert got == wanted
    pages, after = [], start
    while found := w.get("dispatcher", f"/events?after={after}")["events"]:
        assert len(found) <= 200
        pages, after = pages + [e["id"] for e in found], found[-1]["id"]
    assert pages == wanted


def test_a_user_offline_during_the_whole_trip_sees_how_things_are_now(w):
    case = w.case("assigned")
    seen = w.get("sender", "/events")["last_id"]
    w.post("receiver", f"/cases/{case}/answer", {"answer": "declined", "reason": "full"})
    w.post("sender2", "/cases", w.form(receiving_hospital="demo-east"), 201)
    w.post("sender", f"/cases/{case}/hospital", {"receiving_hospital": "demo-east"})
    w.post("receiver2", f"/cases/{case}/answer", {"answer": "accepted"})
    w.steps(case, "on_the_way")
    w.drive(case, line(0, 3500, 0, 3300))
    kinds = [e["type"] for e in w.get("sender", f"/events?after={seen}")["events"]]
    assert kinds[:3] == ["hospital_declined", "hospital_changed", "hospital_accepted"] and "ambulance_left" in kinds
    now = w.get("sender", f"/cases/{case}")
    assert (now["receiving_hospital"]["id"], now["hospital_answer"]["state"], now["driver_step"]) == ("demo-east", "accepted", "on_the_way")
