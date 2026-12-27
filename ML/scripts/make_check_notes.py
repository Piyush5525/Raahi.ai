"""The 30 test notes as a table for a person to check in Excel: ML/data/check_notes.csv, one row for each field.

    .venv\\Scripts\\python.exe ML\\scripts\\make_check_notes.py

It never overwrites the file, because a person's answers may be in it. It measures nothing.
"""
import csv
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
FIELDS = {"reason": "Reason", "needs": "What is needed", "other_need": "Other need", "ambulance_type": "Ambulance type",
          "age_group": "Age group", "contact_person": "Contact person"}
LANGUAGES = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}


def said(value):
    if isinstance(value, list):
        return ", ".join(v.replace("_", " ") for v in value) or "unknown"
    return value


def main():
    out = DATA / "check_notes.csv"
    if out.exists():
        sys.exit(f"{out} exists already and may hold your answers. Move it away first.")
    notes = [json.loads(line) for line in (DATA / "referral_notes.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    with out.open("x", encoding="utf-8-sig", newline="") as f:  # -sig: Excel then shows the Hindi correctly
        table = csv.writer(f)
        table.writerow(["note number", "language", "note", "field", "expected answer", "correct? (yes/no)", "my correction"])
        for n in notes:
            assert set(n["expected"]) == set(FIELDS), n["id"]
            for field, title in FIELDS.items():
                table.writerow([n["id"], LANGUAGES.get(n["lang"], n["lang"]), n["text"], title, said(n["expected"][field]), "", ""])
    print(f"{out.name}: {len(notes)} notes, {len(notes) * len(FIELDS)} rows")


if __name__ == "__main__":
    main()
