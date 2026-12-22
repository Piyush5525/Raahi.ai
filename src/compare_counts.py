"""Compare hand counts (results/manual_count.csv) with the counted crossings.

    python src/compare_counts.py

Stops with a message if any cell is blank. Put 0 where nothing crossed.
"""
import csv
import sys

from count import usable_clips
from track import ROOT
from vehicle_groups import GROUPS

MANUAL = ROOT / "results" / "manual_count.csv"
COUNTS = ROOT / "results" / "counts.csv"
IMGSZ = "960"


def expected_keys(clips):
    """Every (clip, group, direction) that should have a hand count."""
    return [(name, group, direction) for name, config in clips.items()
            for direction in config["direction"].values() for group in GROUPS]


def load_manual(path, clips):
    """{(clip, group, direction): count}. Raises ValueError with a message the user can act on."""
    if not path.exists():
        raise ValueError(f"{path} does not exist.")
    with open(path, newline="", encoding="utf-8-sig") as f:  # -sig: Excel may add a BOM
        rows = list(csv.DictReader(f))
    needed = {"clip", "group", "direction", "manual_count"}
    if not rows or not needed <= rows[0].keys():
        raise ValueError(f"{path.name} needs the columns: {', '.join(sorted(needed))}")
    blank = [r for r in rows if not (r["manual_count"] or "").strip()]
    if blank:
        raise ValueError(f"{len(blank)} of {len(rows)} cells in {path.name} are blank. "
                         "Fill every manual_count cell (0 if nothing crossed), then run again.")
    wanted = set(expected_keys(clips))
    manual = {}
    for line, r in enumerate(rows, 2):
        key = (r["clip"], r["group"], r["direction"])
        value = r["manual_count"].strip()
        if not value.isdigit():
            raise ValueError(f"Line {line}: manual_count must be a whole number, got {value!r}.")
        if key not in wanted:
            raise ValueError(f"Line {line}: no such clip/group/direction: {key}. "
                             "Clip 5009674 now uses 'right to left' and 'left to right' "
                             "(see results/manual_count_clipB_rows.csv).")
        if key in manual:
            raise ValueError(f"Line {line}: duplicate row for {key}.")
        manual[key] = int(value)
    missing = [k for k in expected_keys(clips) if k not in manual]
    if missing:
        raise ValueError(f"{len(missing)} rows are missing from {path.name}, for example {missing[0]}.")
    return manual


def compare(manual, crossings):
    """Rows of (clip, group, direction, manual, counted, difference) where either is non-zero."""
    counted = {}
    for c in crossings:
        key = (c["clip"], c["group"], c["direction"])
        counted[key] = counted.get(key, 0) + 1
    return [(*key, n, counted.get(key, 0), counted.get(key, 0) - n)
            for key, n in manual.items() if n or counted.get(key, 0)]


def main():
    try:
        manual = load_manual(MANUAL, usable_clips())
    except ValueError as error:
        sys.exit(str(error))
    with open(COUNTS, newline="", encoding="utf-8") as f:
        crossings = [r for r in csv.DictReader(f) if r["imgsz"] == IMGSZ]
    rows = compare(manual, crossings)
    header = ["clip", "group", "direction", "manual", "counted", "difference"]
    with open(ROOT / "results" / "count_comparison.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([header, *rows])
    print(*header, sep="  ")
    for row in rows:
        print(*row, sep="  ")
    for name in dict.fromkeys(r[0] for r in rows):
        mine = [r for r in rows if r[0] == name]
        print(f"{name}: hand {sum(r[3] for r in mine)}, counted {sum(r[4] for r in mine)}, "
              f"sum of per-row differences {sum(abs(r[5]) for r in mine)}")
    print("Matching totals can still hide errors that cancel out; check the crops too.")


if __name__ == "__main__":
    main()
