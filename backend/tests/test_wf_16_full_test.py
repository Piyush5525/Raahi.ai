"""Problems found in the full test of 28 December 2026. Each of these failed before it was mended."""
import copy

from wf_world import at, w  # noqa: F401  (w is a fixture)


def newer_finished(w, case, many):
    """That many finished cases, all newer than this one."""
    first = w.flow.store.case(case)
    for n in range(many):
        w.flow.store.save({**copy.deepcopy(first), "id": f"later-{n}", "status": "closed", "created_at": f"2027-01-01T{n // 60:02}:{n % 60:02}:00+00:00",
                           "ambulance": None, "driver_step": None, "request_id": None})


def test_a_running_case_never_falls_off_the_list(w):  # noqa: F811
    case, waiting = w.case("on_the_way"), w.case("handover_done", amb="AMB-03")
    newer_finished(w, case, 205)
    for user in ("sender", "receiver", "dispatcher"):
        found = [c["id"] for c in w.get(user, "/cases")["cases"]]
        assert found[-2:] == [waiting, case] and len(found) == 202, user  # newest first, as before
        assert [c["id"] for c in w.get(user, "/cases?status=open")["cases"]] == [case]
    assert len(w.get("sender", "/cases?status=closed")["cases"]) == 200


def test_no_more_asking_for_an_answer_once_the_ambulance_is_there(w):  # noqa: F811
    case = w.case("on_the_way", answer=None)
    assert w.get("receiver", f"/cases/{case}")["next_action"] == "answer_referral"
    w.steps(case, "reached_hospital")
    assert w.get("receiver", f"/cases/{case}")["next_action"] == "confirm_received"  # the answer is refused now
    w.tick(800, every=1)
    assert not w.events("receiving:demo-south", "hospital_reminder") and not w.events("sending:demo-north", "hospital_no_answer")
    w.post("receiver", f"/cases/{case}/received")
    assert w.get("receiver", f"/cases/{case}")["next_action"] is None
    w.steps(case, "handover_done")
    assert w.get("sender", f"/cases/{case}")["status"] == "closed"


def test_an_endless_last_id_is_refused_like_any_other_nonsense(w):  # noqa: F811
    with w.client.websocket_connect("/api/live") as ws:
        ws.send_text('{"token": "%s", "after": 1e999}' % w.token("sender"))
        assert ws.receive()["code"] == 1008


def test_the_authority_sees_the_newest_emergency_first_whatever_was_changed_last(w):  # noqa: F811
    old, new = w.case("on_the_way"), w.case("on_the_way", amb="AMB-03")
    wanted = [w.alert(new)["id"], w.alert(old)["id"]]
    w.act(old, "acknowledge")
    assert [a["id"] for a in w.get("authority", "/alerts")["alerts"]] == wanted


def test_no_way_on_our_map_is_not_called_outside_the_map(w):  # noqa: F811
    from route_engine import CLOSED, Update

    a, b = (at(0, 0)["lat"], at(0, 0)["lon"]), (at(2000, 0)["lat"], at(2000, 0)["lon"])
    engine, arrivals = w.service.env.engine, w.flow.arrivals
    assert arrivals.between(a, b)["estimate"]["method"] == "road_map"
    arrivals.kept.clear()
    every = tuple(range(len(engine.router.net.edges)))
    engine.board.latest = {"all": Update("all", 1, CLOSED, every, "accident", (None,) * len(every))}
    found = arrivals.between(a, b)["estimate"]
    assert found["method"] == "straight_line" and found["minutes"] > 0
    assert "No open way" in found["how"] and "Outside" not in found["how"]
    here = arrivals.between(a, a)["estimate"]
    assert here["minutes"] == 0 and "Outside" not in here["how"]
    far = arrivals.between((28.9, 77.9), a)["estimate"]
    assert "Outside our road map" in far["how"]
