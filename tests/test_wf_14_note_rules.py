"""The fixed rules around the note reader, without the model. A need may only be taken away when the note plainly says that it is
not needed: a missed ventilator is worse than one too many. Expected results, written by hand."""
import json
import re
from pathlib import Path

import pytest

import note_reader as n

DATA = Path(__file__).resolve().parent.parent / "ml" / "data"


@pytest.mark.parametrize("need, note", [
    ("ventilator", "ventilator yahan nahi hai, wahan chahiye"), ("ventilator", "no ventilator here, need one"), ("ventilator", "ventilator not available here"),
    ("ventilator", "हमारे यहाँ वेंटिलेटर नहीं है"), ("oxygen", "oxygen ke bina nahi reh sakta"), ("icu_bed", "icu bed khali nahi hai yahan"),
    ("ventilator", "no fever, ventilator needed"), ("oxygen", "ऑक्सीजन चाहिए, वेंटिलेटर नहीं चाहिए"), ("specialist", "needs a paediatrician"), ("icu_bed", "आईसीयू चाहिए"),
    ("blood", "patient ko hosh nahi, khoon chahiye")])
def test_in_doubt_a_need_stays(need, note):
    assert n.asked_for(need, note)


@pytest.mark.parametrize("need, note", [
    ("ventilator", "ventilator not needed now but icu bed is a must"), ("ventilator", "no ventilator needed"), ("ventilator", "वेंटिलेटर नहीं चाहिए"),
    ("ventilator", "वेंटिलेटर अभी नहीं चाहिए"), ("blood", "खून की ज़रूरत नहीं"), ("icu_bed", "icu ki zaroorat nahi"), ("oxygen", "oxygen is not required"),
    ("icu_bed", "एनआईसीयू चाहिए"), ("icu_bed", "nicu chahiye"), ("blood", "blood pressure high")])
def test_what_is_plainly_not_needed_goes(need, note):
    assert not n.asked_for(need, note)


@pytest.mark.parametrize("note, kind", [("एएलएस एम्बुलेंस भेजें", "advanced"), ("बीएलएस एम्बुलेंस भेजें", "basic")])
def test_types_in_hindi_letters(note, kind):
    assert n.clean({"ambulance_type": kind}, note)["ambulance_type"] == kind


@pytest.mark.parametrize("note, needs, other", [
    ("Needs ICU and OT, on oxygen", ["icu_bed", "oxygen", "operation_theatre"], "unknown"), ("Ventilator yahan nahi hai, wahan chahiye", ["ventilator"], "unknown"),
    ("NICU chahiye", ["other"], "NICU"), ("बर्न यूनिट चाहिए", ["other"], "बर्न यूनिट"), ("Arrange 2 units blood", ["blood"], "unknown"),
    ("No oxygen, no ICU", "unknown", "unknown"), ("NICU nahi, bachchon ka ICU chahiye", ["icu_bed"], "unknown"), ("Oxygen level 95, khoon ki ulti", "unknown", "unknown")])
def test_what_the_model_missed_is_filled_in_from_the_words(note, needs, other):
    found = n.clean({}, note)
    assert (found["needs"], found["other_need"]) == (needs, other)
    assert n.marks({}, found, note)["needs"] == ("please_check", "medical")


def test_half_a_reason_is_not_sure():
    note = "Slipped in bathroom, wrist fracture, 45 yr. ICU not needed."
    for reason, check in (("wrist fracture", "please_check"), ("Slipped in bathroom, wrist fracture", "sure")):
        raw = {"reason": reason}
        assert n.marks(raw, n.clean(raw, note), note)["reason"][0] == check


def test_new_notes_are_not_copies_of_the_checked_ones_and_say_that_nobody_checked_them():
    words = lambda t: set(re.findall(r"[^\s.,।]+", t.lower()))
    seen = [json.loads(line)["text"] for line in (DATA / "referral_notes.jsonl").read_text(encoding="utf-8").splitlines()]
    for name, many in (("practice", 40), ("final", 20)):
        rows = [json.loads(line) for line in (DATA / f"{name}_notes.jsonl").read_text(encoding="utf-8").splitlines()]
        assert len(rows) == many and {r["checked_by"] for r in rows} == {"not checked by a person"}
        for r in rows:
            for old in seen:
                a, b = words(r["text"]), words(old)
                assert len(a & b) / len(a | b) < 0.6, (r["text"], old)
        seen += [r["text"] for r in rows]
