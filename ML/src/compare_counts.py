"""Compare hand counts (ML/results/manual_count.csv) with the model's counts.

    python ML/src/compare_counts.py

Shows every saved set of counts side by side. Stops with a message if a hand
count that is needed is blank. Clips marked manual_counted: false are skipped.
"""
import csv
import sys

from count import usable_clips
from track import ROOT
from vehicle_groups import GROUPS

RESULTS = ROOT / "results"
MANUAL = RESULTS / "manual_count.csv"
# label -> file of counted crossings, all at imgsz 960
SOURCES = {
    "before fixes": RESULTS / "snapshots" / "counts_before_fixes.csv",
    "after fixes": RESULTS / "snapshots" / "counts_after_fixes.csv",
    "live S": RESULTS / "counts.csv",
    "live X": RESULTS / "counts_X_960.csv",
}


def countable(clips):
    return {n: c for n, c in clips.items() if c.get("manual_counted", True)}


def expected_keys(clips):
    """Every (clip, group, direction) that should have a hand count."""
    return [(name, group, direction) for name, config in clips.items()
            for direction in config["direction"].values() for group in GROUPS]


def load_manual(path, clips):
    """{(clip, group, direction): count} for the hand-counted clips.

    Raises ValueError with a message the user can act on.
    """
    if not path.exists():
        raise ValueError(f"{path} does not exist.")
    with open(path, newline="", encoding="utf-8-sig") as f:  # -sig: Excel may add a BOM
        rows = list(csv.DictReader(f))
    needed = {"clip", "group", "direction", "manual_count"}
    if not rows or not needed <= rows[0].keys():
        raise ValueError(f"{path.name} needs the columns: {', '.join(sorted(needed))}")
    skipped = set(clips) - set(countable(clips))
    rows = [(line, r) for line, r in enumerate(rows, 2) if r["clip"] not in skipped]
    blank = [r for _, r in rows if not (r["manual_count"] or "").strip()]
    if blank:
        raise ValueError(f"{len(blank)} of {len(rows)} cells in {path.name} are blank. "
                         "Fill every manual_count cell (0 if nothing crossed), then run again.")
    wanted = set(expected_keys(countable(clips)))
    manual = {}
    for line, r in rows:
        key = (r["clip"], r["group"], r["direction"])
        value = r["manual_count"].strip()
        if not value.isdigit():
            raise ValueError(f"Line {line}: manual_count must be a whole number, got {value!r}.")
        if key not in wanted:
            raise ValueError(f"Line {line}: no such clip/group/direction: {key}.")
        if key in manual:
            raise ValueError(f"Line {line}: duplicate row for {key}.")
        manual[key] = int(value)
    missing = [k for k in expected_keys(countable(clips)) if k not in manual]
    if missing:
        raise ValueError(f"{len(missing)} rows are missing from {path.name}, for example {missing[0]}.")
    return manual


def tally(crossings):
    counted = {}
    for c in crossings:
        key = (c["clip"], c["group"], c["direction"])
        counted[key] = counted.get(key, 0) + 1
    return counted


def clip_table(name, manual, tallies):
    """Rows for one clip: per group and direction, then total and sum of per-group errors."""
    keys = [k for k in manual if k[0] == name]
    shown = [k for k in keys if manual[k] or any(t.get(k) for t in tallies.values())]
    body = [[f"{group} {direction}", manual[name, group, direction],
             *(t.get((name, group, direction), 0) for t in tallies.values())] for name, group, direction in shown]
    body.append(["TOTAL", sum(manual[k] for k in keys), *(sum(t.get(k, 0) for k in keys) for t in tallies.values())])
    body.append(["sum of per-group errors", "-",
                 *(sum(abs(t.get(k, 0) - manual[k]) for k in keys) for t in tallies.values())])
    return body


def md_table(header, body):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in body])


def main():
    clips = usable_clips()
    try:
        manual = load_manual(MANUAL, clips)
    except ValueError as error:
        sys.exit(str(error))
    tallies = {}
    for label, path in SOURCES.items():
        if path.exists():
            with open(path, newline="", encoding="utf-8") as f:
                tallies[label] = tally(csv.DictReader(f))
    parts = ["# Hand counts vs model (imgsz 960)"]
    for name, config in clips.items():
        if name not in countable(clips):
            parts.append(f"## {name}\n\nSKIPPED: not counted by hand.")
            continue
        parts.append(f"## {name}")
        if config.get("manual_note"):
            parts.append(f"**Note:** {config['manual_note']}")
        parts.append(md_table(["group and direction", "manual", *tallies], clip_table(name, manual, tallies)))
    parts.append("A matching total can hide errors that cancel out. Even the per-group error sum cannot see "
                 "a miss and a false count of the same group.")
    text = "\n\n".join(parts)
    (RESULTS / "count_comparison.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
