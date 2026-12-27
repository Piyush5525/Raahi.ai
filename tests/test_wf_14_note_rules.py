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
    for name, many in (("practice", 40), ("final", 20), ("blood", 15)):
        rows = [json.loads(line) for line in (DATA / f"{name}_notes.jsonl").read_text(encoding="utf-8").splitlines()]
        assert len(rows) == many and {r["checked_by"] for r in rows} == {"not checked by a person"}
        for r in rows:
            for old in seen:
                a, b = words(r["text"]), words(old)
                assert len(a & b) / len(a | b) < 0.6, (r["text"], old)
        seen += [r["text"] for r in rows]


BLOOD = ["Platelets needed", "arrange platelet", "Plasma required", "4 units FFP", "F.F.P. chahiye", "PRBC 2 units", "PRBCs to be given", "packed cells required", "packed red cells",
         "2 blood units", "3 units of blood", "Needs blood", "Needs ICU and blood", "platelets chahiye", "platlets kam hain, chadhana hai", "pletlets chahiye", "plazma chahiye",
         "packed cell lagega", "2 unit blood lagega", "khoon chahiye", "khoon ki 2 botal", "khoon ki zaroorat hai", "blood chadhana hai", "प्लेटलेट्स चाहिए", "प्लाज्मा चाहिए", "प्लाज़्मा चढ़ाना है",
         "एफएफपी चाहिए", "पीआरबीसी चाहिए", "पैक्ड सेल चाहिए", "ब्लड चाहिए", "दो यूनिट ब्लड", "ब्लड यूनिट चाहिए", "खून की दो यूनिट चाहिए", "ख़ून चाहिए", "रक्त चाहिए",
         "Blood pressure low, blood needed", "Blood test done. Platelets required", "ब्लड प्रेशर कम है, ब्लड चाहिए", "platelets not available here, please arrange"]
NO_BLOOD = ["Blood pressure 90/60", "blood test done", "Blood tests needed", "blood sugar 320", "blood report attached", "Needs blood test", "needs blood pressure check", "blood ki report saath hai",
            "blood ka test karwana hai", "khoon ki jaanch ho gayi", "khoon ka test", "platelet count 90,000", "plasma glucose 210", "ब्लड प्रेशर कम है", "ब्लड शुगर ज़्यादा है", "ब्लड टेस्ट चाहिए",
            "ब्लड रिपोर्ट साथ है", "खून की जाँच चाहिए", "खून की जांच हुई", "खून की रिपोर्ट चाहिए", "रक्तचाप कम है", "रक्त शर्करा ज़्यादा", "Platelets not needed", "no platelets needed",
            "Blood ki zaroorat nahi", "प्लेटलेट्स नहीं चाहिए", "plasma nahi chahiye", "BP low"]


@pytest.mark.parametrize("note", BLOOD)
def test_blood_words_are_blood_with_or_without_the_model(note):
    for raw in ({}, {"needs": ["blood"]}):
        found = n.clean(raw, note)
        assert found["needs"] == ["blood"] or "icu_bed" in found["needs"] and "blood" in found["needs"]
        assert n.marks(raw, found, note)["needs"] == ("please_check", "medical")


@pytest.mark.parametrize("note", NO_BLOOD)
def test_what_only_sounds_like_blood_is_not_filled_in_even_if_the_model_says_so(note):
    for raw in ({}, {"needs": ["blood"]}):
        assert n.clean(raw, note)["needs"] == "unknown"


@pytest.mark.parametrize("note, other, needs, left", [
    ("Please arrange platelets", "platelets", ["blood"], "unknown"), ("4 units of plasma chahiye", "4 units of plasma", ["blood"], "unknown"),
    ("Platelets and dialysis needed", "Platelets and dialysis", ["blood", "other"], "Platelets and dialysis"), ("CT scan and FFP", "CT scan", ["blood", "other"], "CT scan"),
    ("Blood test needed", "Blood test", ["other"], "Blood test")])
def test_platelets_are_blood_and_not_another_need(note, other, needs, left):
    found = n.clean({"needs": ["other"], "other_need": other}, note)
    assert (found["needs"], found["other_need"]) == (needs, left)
