"""Staff fill in the form while the AI reads, and never lose what they typed. The model is a stand-in. Expected results, written by hand:
- the start answers at once with "reading"; nothing else waits for the AI;
- a field that a person has touched is never among `fields`, also if they emptied it, also if they touched it after the start;
- what the AI found for such a field is told apart (`not_filled`), so that a ventilator in the note is not lost silently;
- a reading belongs to one user, is never stored on disk, and is gone after 2 minutes;
- an extra need can be left out when the form is sent, and it stays out."""
import json
import threading
import time

import pytest

from test_wf_9_bad_input import ai  # noqa: F401
from wf_world import MARK, w  # noqa: F401

NOTE = "62 yr, chest pain. ICU, ventilator and platelets needed. Contact Dr Rao."
SAID = {"reason": "chest pain", "needs": ["icu_bed", "ventilator"], "other_need": "unknown", "ambulance_type": "unknown", "contact_person": "Dr Rao", "note": "unknown"}
FIELDS = {"reason", "needs", "other_need", "ambulance_type", "age_group", "contact_person", "note"}
PATH = "/referrals/note-readings"


@pytest.fixture
def slow(ai):  # noqa: F811
    """A reading that ends when the test says so."""
    world, go = ai(answer=SAID), threading.Event()
    fill = world.reader.fill
    world.reader.fill = lambda *a, **k: go.wait(20) and fill(*a, **k)
    world.go = go
    yield world
    go.set()


def look(world, one, *typed, user="sender", code=200):
    return world.get(user, f"{PATH}/{one}" + ("?" + "&".join(f"typed={t}" for t in typed) if typed else ""), code)


def done(world, one, *typed):
    world.go.set()
    for _ in range(200):
        said = look(world, one, *typed)
        if said["ai"] != "reading":
            return said
        time.sleep(0.02)
    raise AssertionError("still reading")


def test_the_screen_is_told_and_the_form_can_be_sent_meanwhile(slow):
    begun = time.monotonic()
    said = slow.post("sender", PATH, {"text": NOTE})
    assert time.monotonic() - begun < 1 and said["ai"] == "reading" and said["fields"] is None and said["limit_s"] == 20 and said["id"]
    slow.tick(6)
    assert (now := look(slow, said["id"]))["ai"] == "reading" and now["seconds"] == 6
    slow.case()
    end = done(slow, said["id"])
    assert end["ai"] == "ready" and set(end["fields"]) == FIELDS and end["not_filled"] == {} and end["staff_must_confirm"] is True
    assert end["fields"]["needs"]["value"] == ["icu_bed", "ventilator", "blood"]


def test_the_same_answer_as_without_a_screen_that_waits(slow):
    one = slow.post("sender", PATH, {"text": NOTE})["id"]
    assert done(slow, one)["fields"] == slow.post("sender", "/referrals/from-note", {"text": NOTE})["fields"]


def test_typed_before_during_and_after(slow):
    one = slow.post("sender", PATH, {"text": NOTE, "typed": ["reason"]})["id"]
    look(slow, one, "contact_person")
    end = done(slow, one)
    assert set(end["fields"]) == FIELDS - {"reason", "contact_person"} and set(end["not_filled"]) == {"reason", "contact_person"} and "kept" in end["message"]
    later = look(slow, one, "age_group")
    assert set(later["fields"]) == FIELDS - {"reason", "contact_person", "age_group"}
    assert set(look(slow, one)["fields"]) == set(later["fields"]), "once touched, always the person's"


def test_needs_that_a_person_chose_stay_and_a_missed_ventilator_is_still_told(slow):
    end = done(slow, slow.post("sender", PATH, {"text": NOTE, "typed": ["needs"]})["id"])
    assert "needs" not in end["fields"] and "other_need" not in end["fields"]
    assert "ventilator" in end["not_filled"]["needs"]["value"] and end["not_filled"]["needs"]["check"] == "please_check"


def test_all_typed(slow):
    end = done(slow, slow.post("sender", PATH, {"text": NOTE, "typed": sorted(FIELDS)})["id"])
    assert end["ai"] == "ready" and end["fields"] == {} and set(end["not_filled"]) == {"reason", "needs", "age_group", "contact_person"}


@pytest.mark.parametrize("state, says", [("off", "off"), ("failed", "off"), ("low_memory", "off"), ("loading", "loading")])
def test_no_ai(ai, state, says):  # noqa: F811
    world = ai()
    world.reader.state = state
    said = world.post("sender", PATH, {"text": NOTE})
    assert said["ai"] == says and said["id"] is None and said["fields"] is None and "by hand" in said["message"]


@pytest.mark.parametrize("error", [TimeoutError("busy"), ValueError("cut off"), MemoryError()])
def test_a_model_that_fails(slow, error):
    slow.reader.error = error
    end = done(slow, slow.post("sender", PATH, {"text": NOTE, "typed": ["reason"]})["id"])
    assert end["ai"] == "off" and end["fields"] is None and end["not_filled"] == {} and "by hand" in end["message"]


def test_a_model_that_never_ends(slow):
    one = slow.post("sender", PATH, {"text": NOTE})["id"]
    slow.tick(45)
    assert look(slow, one)["ai"] == "reading"
    slow.tick(1)
    assert look(slow, one)["ai"] == "off"
    slow.go.set()
    look(slow, one, code=404)


def test_only_for_the_one_who_started_it_and_not_for_long(slow):
    one = slow.post("sender", PATH, {"text": NOTE})["id"]
    look(slow, one, user="sender2", code=404)
    assert done(slow, one)["ai"] == "ready"
    slow.tick(119)
    assert look(slow, one)["ai"] == "ready"
    slow.tick(2)
    assert slow.flow.notes.readings == {}, "the server forgets by itself, without being asked"
    look(slow, one, code=404)


def test_nothing_is_stored_or_printed(slow, capfd):
    one = slow.post("sender", PATH, {"text": f"{MARK} chest pain", "typed": ["reason"]})["id"]
    done(slow, one)
    assert MARK not in "".join(slow.tables().values()) and (slow.where or MARK.encode() not in slow.db.read_bytes()) and MARK not in "".join(capfd.readouterr())
    assert slow.flow.store._run("SELECT COUNT(*) AS n FROM wf_events")[0]["n"] == 0 and slow.get("sender", "/cases")["cases"] == []


@pytest.mark.parametrize("body", [{"text": ""}, {"text": "x" * 601}, {"text": NOTE, "typed": ["priority"]}, {"text": NOTE, "typed": "reason"}, {"text": NOTE, "more": 1}])
def test_bad_input(slow, body):
    slow.post("sender", PATH, body, 422)


def test_both_ways_share_one_limit(slow):
    slow.go.set()
    for k in range(10):
        slow.post("sender", (PATH, "/referrals/from-note")[k % 2], {"text": NOTE})
    slow.post("sender", PATH, {"text": NOTE}, 429)


# ---- the list of needs

def test_an_extra_need_can_be_taken_away(slow):
    slow.go.set()
    found = slow.post("sender", "/referrals/from-note", {"text": NOTE})["fields"]["needs"]["value"]
    assert "blood" in found
    left = [n for n in found if n != "blood"]
    case = slow.post("sender", "/cases", slow.form(needs=left, ai_filled=["needs"]), 201)
    assert case["referral"]["needs"] == left
    for user in ("sender", "receiver"):
        seen = slow.get(user, f"/cases/{case['id']}")
        assert "blood" not in json.dumps([seen["referral"]["needs"], seen.get("readiness")]), user
    assert slow.post("sender", "/hospitals/shortlist", {"needs": left})["hospitals"]


def test_every_need_can_be_taken_away_also_the_other_one(slow):
    case = slow.post("sender", "/cases", slow.form(needs=[], other_need=None, ai_filled=["needs"]), 201)
    assert case["referral"]["needs"] == [] and case["referral"]["other_need"] is None
    slow.post("sender", "/cases", slow.form(needs=["icu_bed"], other_need=None), 201)
