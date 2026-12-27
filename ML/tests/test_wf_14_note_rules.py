"""The fixed rules around the note reader, without the model. A need may only be taken away when the note plainly says that it is
not needed: a missed ventilator is worse than one too many. Expected results, written by hand."""
import json
import re
from pathlib import Path

import pytest

import note_reader as n

DATA = Path(__file__).resolve().parent.parent / "data"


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


def test_half_a_reason_is_not_sure_when_the_other_half_is_about_blood():
    note = "Cut on the arm, blood coming from wound, 40 yr."
    raw = {"reason": "Cut on the arm"}
    assert n.marks(raw, n.clean(raw, note), note)["reason"][0] == "please_check"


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


LOST = ["Blood in urine since 2 days", "blood in stool", "Blood in sputum, cough", "vomiting blood", "Vomited blood twice", "coughing up blood",
        "coughing out blood since morning", "spitting blood", "passing blood in stool", "lost a lot of blood", "blood loss 500 ml", "blood clot in leg",
        "blood cancer", "bleeding, blood from ear", "blood coming from nose", "khoon ki ulti", "khoon ki ultiyan ho rahi hain", "khoon wali ulti",
        "peshab me khoon", "peshab mein khoon aa raha hai", "potty me blood", "khansi me khoon", "naak se khoon beh raha hai", "muh se khoon aaya",
        "khoon beh gaya", "khoon bahut nikla", "khoon ruk nahi raha", "sir me khoon jama hai", "khoon me infection", "khoon ka thakka", "पेशाब में खून",
        "खून की उल्टी", "खून की उल्टियाँ हो रही हैं", "नाक से खून आ रहा है", "खांसी में खून", "खून बह रहा है", "बहुत खून बह गया", "दिमाग में खून का थक्का",
        "ब्लड कैंसर", "मल में खून", "Blood in urine, ICU chahiye", "khoon ki ulti, ventilator chahiye", "on blood thinners", "blood mixed sputum",
        "blood stained vomit"]
ASKED = ["vomiting blood, needs blood", "Blood loss, arrange blood", "khoon beh gaya, khoon chahiye", "khoon ki ulti hai aur khoon chadhana hai",
        "khoon ki kami, khoon chadhana padega", "2 unit khoon", "khoon ki zaroorat", "khoon dena hoga", "khoon ka intezam kar dein", "blood ka intzaam karein",
        "blood arrange karna hai", "blood to be arranged", "Blood required in OT", "need blood in ambulance", "keep blood ready", "blood chahiye emergency me",
        "emergency me khoon chahiye", "OT me khoon chahiye", "ambulance me blood chahiye", "khoon turant chahiye", "खून चढ़ाना है", "खून का इंतज़ाम करें",
        "खून लगेगा", "दो यूनिट खून", "ऑपरेशन में खून चाहिए", "पेशाब में खून, खून चढ़ाना है", "खून बहुत बह गया, दो यूनिट खून चाहिए", "send blood from blood bank",
        "to be transfused", "blood transfusion", "urgent blood needed", "O negative blood needed", "give blood", "khoon ki 2 botal chahiye",
        "Hb 5 blood lagana hai", "blod needed", "needs bloood", "khun chahiye", "khoon khatam ho gaya hai yahan, chahiye"]


@pytest.mark.parametrize("note", LOST)
def test_blood_that_is_lost_or_ill_is_no_need_for_blood(note):
    for raw in ({}, {"needs": ["blood"]}):
        assert "blood" not in n.clean(raw, note)["needs"]


@pytest.mark.parametrize("note", ASKED)
def test_blood_that_is_asked_for_stays_also_beside_blood_that_is_lost(note):
    for raw in ({}, {"needs": ["blood"]}):
        assert "blood" in n.clean(raw, note)["needs"]


def test_where_it_is_not_plain_the_model_is_believed():
    for note in ("khoon ki kami hai", "blood group O positive", "Hb 5, blood"):
        assert n.clean({"needs": ["blood"]}, note)["needs"] == ["blood"]


@pytest.mark.parametrize("note, need", [
    ("on oxegen 6 L", "oxygen"), ("oxigen laga hai", "oxygen"), ("oxygn chahiye", "oxygen"), ("आक्सिजन चाहिए", "oxygen"), ("Ventilater may be needed", "ventilator"),
    ("ventillator chahiye", "ventilator"), ("वेंटीलेटर लग सकता है", "ventilator"), ("आई.सी.यू. में बेड चाहिए", "icu_bed"), ("I.C.U. bed", "icu_bed"), ("bloood needed", "blood")])
def test_a_slip_in_a_vital_word_does_not_lose_it(note, need):
    assert need in n.clean({}, note)["needs"]


def test_other_words_are_not_taken_for_slips():
    note = "khoob khansi, flood me phas gaya, dr khan ko batao, oxen, bloom"
    assert n.spelt(note) == note and n.clean({"needs": ["blood", "oxygen"]}, note)["needs"] == "unknown"


@pytest.mark.parametrize("note", ["ICU aur ventilator ki zarurat nahi", "ICU and ventilator not needed", "ventilator aur ICU ki zaroorat nahi hai"])
def test_two_things_that_are_not_needed(note):
    assert n.clean({"needs": ["icu_bed", "ventilator"]}, note)["needs"] == "unknown"


def test_what_is_wanted_stays_beside_what_is_not():
    assert n.clean({}, "ICU chahiye ventilator ki zarurat nahi")["needs"] == ["icu_bed"]


def test_the_second_new_notes_are_new_too():
    words = lambda t: set(re.findall(r"[^\s.,।]+", t.lower()))
    rows = {name: [json.loads(line) for line in (DATA / f"{name}_notes.jsonl").read_text(encoding="utf-8").splitlines()]
            for name in ("referral", "practice", "final", "blood", "practice2", "final2")}
    assert (len(rows["practice2"]), len(rows["final2"])) == (30, 20)
    seen = [r["text"] for name in ("referral", "practice", "final", "blood") for r in rows[name]]
    for name in ("practice2", "final2"):
        for r in rows[name]:
            assert r["checked_by"] == "not checked by a person"
            assert all(len(words(r["text"]) & words(old)) / len(words(r["text"]) | words(old)) < 0.6 for old in seen), r["text"]
        seen += [r["text"] for r in rows[name]]
