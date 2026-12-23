"""The hospital list: duplicates joined, doubtful entries set apart, nothing lost."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import hospital_list  # noqa: E402
from hospital_list import curate  # noqa: E402

CONFIG = {"join": [{"name": "Big Hospital", "at": [28.5, 77.2],
                    "also": [{"name": "BIG HOSPITAL GATE", "at": [28.501, 77.2]}]}],
          "check": [{"name": "Some Infotech", "why": "a computer business"},
                    {"name": "Big Hospital", "at": [28.6, 77.1], "why": "far from the real one"}]}


def entry(name, lat=28.5, lon=77.2):
    return {"name": name, "lat": lat, "lon": lon}


def test_duplicates_become_one_entry_that_keeps_their_names():
    out = curate([entry("Big Hospital"), entry("BIG HOSPITAL GATE", 28.501)], CONFIG)
    assert out == [{**entry("Big Hospital"), "also": ["BIG HOSPITAL GATE"]}]


def test_doubtful_entries_are_marked_with_the_reason_and_kept():
    out = curate([entry("Some Infotech"), entry("Big Hospital"), entry("Big Hospital", 28.6, 77.1)], CONFIG)
    assert [(h["name"], h.get("check")) for h in out] == [
        ("Some Infotech", "a computer business"), ("Big Hospital", None), ("Big Hospital", "far from the real one")]


def test_without_the_main_entry_a_duplicate_is_still_listed():
    assert curate([entry("BIG HOSPITAL GATE", 28.501)], CONFIG) == [entry("BIG HOSPITAL GATE", 28.501)]


def test_main_hospitals_are_marked_with_aiims_emergency_first_in_the_list():
    config = yaml.safe_load(hospital_list.CONFIG.read_text(encoding="utf-8"))
    assert config["main"][0]["name"] == "AIIMS Emergency"
    shown = hospital_list.curate([{"name": r["name"], "lat": r["at"][0], "lon": r["at"][1]} for r in config["main"]])
    assert [h.get("main") for h in shown] == list(range(len(config["main"])))


def test_the_checking_sheet_covers_every_listed_hospital_and_claims_nothing_is_checked():
    sheet = yaml.safe_load((hospital_list.CONFIG.parent / "hospitals_checked.yaml").read_text(encoding="utf-8"))
    config = yaml.safe_load(hospital_list.CONFIG.read_text(encoding="utf-8"))
    assert len(sheet["hospitals"]) >= 60 and {h["status"] for h in sheet["hospitals"]} == {"not checked"}
    names = {h["name"] for h in sheet["hospitals"]}
    assert {r["name"] for r in config["main"] + config["check"]} <= names
