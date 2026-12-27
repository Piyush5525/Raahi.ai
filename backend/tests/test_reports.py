"""System 5 tests. Every report here is fictional. Expectations are in reports_cases.yaml."""
import random
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from incidents import Desk
from incidents import ROOT

SPEC = yaml.safe_load((ROOT / "tests" / "reports_cases.yaml").read_text(encoding="utf-8"))
START = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)


def at(minute):
    return START + timedelta(minutes=minute)


def raw(event):
    lat, lon = SPEC["positions"][event["pos"]] if isinstance(event["pos"], str) else event["pos"]
    return {"report_id": event["id"], "source_type": event["src"][0], "source_id": event["src"][1],
            "observed_at": at(event["at"]), "received_at": at(event.get("recv", event["at"])), "lat": lat, "lon": lon,
            "type": event.get("type", "accident"), "passability": event.get("pass", "unsure"),
            "direction": event.get("dir", "N"), "vehicle_class": event.get("veh", "all"),
            "road_id": event.get("road"), "note": event.get("note", ""), "corrects": event.get("corrects")}


def play(events):
    desk, rejected, duplicates, refused = Desk(), {}, 0, 0
    for event in events:
        kind, e = next(iter(event.items()))
        if kind == "report":
            state, reason = desk.submit(raw(e))
            duplicates += state == "duplicate"
            if state == "rejected":
                rejected[e["id"]] = reason
        else:
            role, actor = e["by"]
            refused += not getattr(desk, kind)(e["id"], actor, role, at(e["at"]), e["why"])
    return desk, rejected, duplicates, refused


def members(incident):
    return frozenset(r.report_id for r in incident.reports)


@pytest.mark.parametrize("name", list(SPEC["cases"]))
def test_case_matches_what_was_written_first(name):
    case, expect = SPEC["cases"][name], SPEC["cases"][name]["expect"]
    desk, rejected, duplicates, refused = play(case["events"])
    found = {members(i): i for i in desk.incidents(at(case["now"]))}
    assert set(found) == {frozenset(i["has"]) for i in expect["incidents"]}
    for want in expect["incidents"]:
        got = found[frozenset(want["has"])]
        actual = {"status": got.status, "sources": got.sources, "closed": got.road_closed,
                  "overdue": got.overdue, "priority": got.priority}
        assert {k: actual[k] for k in want if k != "has"} == {k: v for k, v in want.items() if k != "has"}, want["has"]
    assert set(rejected) == set(expect.get("rejected", {}))
    for report_id, word in expect.get("rejected", {}).items():
        assert word in rejected[report_id]
    assert duplicates == expect.get("duplicates", 0)
    assert refused == expect.get("refused", 0)
    if "links" in expect:
        of = {r: i for i in found.values() for r in members(i)}
        wanted = {frozenset((of[a].incident_id, of[b].incident_id)) for a, b in expect["links"]}
        linked = {frozenset((i.incident_id, other)) for i in found.values() for other in i.possible_matches}
        assert linked == wanted


def test_arrival_order_does_not_change_the_result():
    def snapshot(desk):
        return sorted((sorted(members(i)), i.status, i.sources, i.priority) for i in desk.incidents(at(30)))

    for name, case in SPEC["cases"].items():
        reports = [e for e in case["events"] if "report" in e and "corrects" not in e["report"]]
        if len(reports) != len(case["events"]):
            continue  # actions and corrections refer to earlier reports
        expected = snapshot(play(reports)[0])
        for seed in range(10):
            assert snapshot(play(random.Random(seed).sample(reports, len(reports)))[0]) == expected, name


def test_times_must_be_utc():
    data = raw({"id": "a", "src": ["app_user", "u1"], "at": 0, "pos": "P"})
    for bad in (datetime(2026, 12, 1, 6, 0), "2026-12-01T11:30:00+05:30", "yesterday"):
        state, reason = Desk().submit({**data, "observed_at": bad})
        assert state == "rejected" and "observed_at" in reason


def test_log_says_who_when_and_why_including_refusals():
    desk = play(SPEC["cases"]["app_users_and_cameras_cannot_close"]["events"])[0]
    assert [(x["what"], x["who"], x["why"]) for x in desk.log] == [
        ("refused close", "u1", "I am here"), ("refused verify", "cam7", "seen")]
    assert all(x["when"] for x in desk.log)


def test_a_decision_needs_a_reason():
    desk = play(SPEC["cases"]["three_independent_reports"]["events"])[0]
    assert not desk.close("a", "o1", "operator", at(4), "  ")
    assert not desk.incidents(at(5))[0].road_closed


def test_a_later_review_restarts_the_overdue_clock():
    desk = play(SPEC["cases"]["verified_closure_does_not_expire"]["events"])[0]
    assert desk.incidents(at(1100))[0].overdue
    assert desk.verify("a", "o1", "operator", at(1000), "still blocked")
    after = desk.incidents(at(1100))[0]
    assert not after.overdue and after.road_closed


def test_nothing_is_thrown_away():
    desk = play(SPEC["cases"]["open_against_closed"]["events"])[0]
    incident = desk.incidents(at(5))[0]
    assert len(incident.reports) == 2 and {p for _, p in incident.claims} == {"open", "closed"}


@pytest.mark.parametrize("vehicles, signal, status, passability", [
    ("all_blocked_green", "green", "suspected_closed", "closed"),
    ("stops_after_traffic", "unknown", "partial", "unsure"),
])
def test_system_2_output_is_taken_as_camera_reports(vehicles, signal, status, passability):
    """Real System 2 code on a SIMULATED scene, fed once a second into a desk."""
    from access_sim import LANES, THREE, drive, run, scenarios, stream
    from reports_camera import CameraReporter

    if vehicles == "all_blocked_green":
        scene = scenarios()[vehicles][1]
    else:
        scene = stream([LANES[0], LANES[2]], 6, 150) + [drive(LANES[1], s) for s in range(0, 30, 6)] \
            + [drive(LANES[1], 30, stop_at=0.45)]
    results = run(THREE, scene, 150, signal, None, "north")
    assert results[-1]["status"] == status
    desk = Desk()
    camera = CameraReporter(desk.config, "cam7", 28.6139, 77.2090, "R1", "N")
    for second, result in enumerate(results):
        for data in camera.reports(result, at(second / 60)):
            assert desk.submit(data) == ("accepted", "")
    incident, = desk.incidents(at(3))
    assert len(incident.reports) == 1  # 150 seconds of one condition is one report
    assert (incident.sources, incident.status, incident.road_closed) == (1, "unverified", False)
    assert incident.reports[0].passability == passability and incident.reports[0].type != "accident"
    assert not desk.close(incident.incident_id, "cam7", "camera", at(3), "sure")


CARDS = yaml.safe_load((ROOT / "tests" / "cards_cases.yaml").read_text(encoding="utf-8"))["cases"]


def card_sets(grouped):
    return sorted(sorted(r.report_id for i in card for r in i.reports) for card in grouped)


@pytest.mark.parametrize("name", list(CARDS))
def test_cards_match_what_was_written_first(name):
    from operator_view import cards
    desk = play(CARDS[name]["events"])[0]
    found = desk.incidents(at(55))
    before = [(i.incident_id, members(i), i.sources, i.status, list(i.possible_matches)) for i in found]
    assert card_sets(cards(found, desk.config)) == sorted(sorted(c) for c in CARDS[name]["cards"])
    assert [(i.incident_id, members(i), i.sources, i.status, list(i.possible_matches)) for i in found] == before


def test_a_decision_on_one_incident_leaves_the_others_on_its_card_alone():
    from operator_view import cards
    desk = play(CARDS["unknown_direction_shares_a_card"]["events"])[0]
    assert desk.close("n", "o1", "operator", at(3), "seen by patrol")
    card, = cards(desk.incidents(at(5)), desk.config)
    assert {i.incident_id: i.road_closed for i in card} == {"n": True, "u": False}


def test_the_view_escapes_what_reporters_write():
    from operator_view import cards, render
    desk = Desk()
    assert desk.submit({**raw({"id": "a", "src": ["app_user", "u1"], "at": 0, "pos": "P"}),
                        "note": "<script>alert(1)</script>"})[0] == "accepted"
    page = render(cards(desk.incidents(at(1)), desk.config), "test")
    assert "<script>" not in page and "&lt;script&gt;" in page
