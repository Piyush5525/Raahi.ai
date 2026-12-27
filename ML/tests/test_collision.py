import ast
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))
from collision_data import balanced_pick, source_of, split_sources  # noqa: E402
from collision_metrics import (IGNORE, INCIDENT, NORMAL, auc, average_precision, best_f1_threshold,  # noqa: E402
                               clip_outcome, events, label, precision_recall, windows)


def test_windows_cover_two_seconds_at_8_fps():
    w = windows(24, 8, 2.0, 0.5)
    assert [i for i, _, _ in w] == [0, 4, 8]
    assert w[0] == (0, 0.0, 15 / 8)
    assert windows(15, 8, 2.0, 0.5) == []


@pytest.mark.parametrize("start,end,expected", [
    (0.0, 1.9, NORMAL),     # ends more than 1 s before the accident at 5 s
    (2.0, 4.0, NORMAL),     # ends exactly 1 s before
    (2.5, 4.4, IGNORE),     # too close before
    (3.5, 5.4, INCIDENT),   # contains it
    (8.0, 9.9, INCIDENT),   # starts 3 s after
    (8.5, 10.4, IGNORE),    # aftermath
])
def test_labels(start, end, expected):
    assert label(start, end, 5.0, 1.0, 3.0) == expected


def test_average_precision():
    assert average_precision([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0
    assert average_precision([1, 0, 1, 0], [0.9, 0.8, 0.7, 0.1]) == pytest.approx(0.5 + 0.5 * 2 / 3)
    assert average_precision([1, 0, 0, 0], [0, 0, 0, 0]) == 0.25  # a constant score gives the prevalence


def test_within_clip_auc():
    assert auc([0, 0, 1, 1], [1, 2, 3, 4]) == 1.0
    assert auc([0, 1], [5, 5]) == 0.5
    assert np.isnan(auc([1, 1], [1, 2]))


def test_threshold_and_precision_recall():
    labels, scores = [0, 0, 1, 1], [0.1, 0.6, 0.5, 0.9]
    t = best_f1_threshold(labels, np.array(scores))
    assert t == 0.5 and precision_recall(labels, scores, t) == (2 / 3, 1.0)
    p, r = precision_recall(labels, scores, 2.0)
    assert np.isnan(p) and r == 0.0


def test_one_alarm_per_event():
    ends = [1, 1.5, 2, 5, 9, 9.5]
    assert events(ends, [1, 1, 1, 1, 1, 0], 2.0) == [(1, 2), (5, 5), (9, 9)]


def test_clip_outcome_counts_delay_and_false_alarms():
    ends = [2, 3, 4, 6, 7]
    labels = [NORMAL, NORMAL, NORMAL, INCIDENT, INCIDENT]
    out = clip_outcome(ends, labels, [1, 0, 0, 0, 1], 5.5, 2.0)
    assert out["detected"] and out["delay_s"] == 1.5 and not out["already_alarming"]
    assert out["false_events"] == 1 and out["normal_s"] == 4
    always = clip_outcome(ends, labels, [1, 1, 1, 1, 1], 5.5, 2.0)
    assert always["already_alarming"] and always["false_events"] == 1


def test_source_and_splits_do_not_leak():
    assert source_of("real_videos/unS0-TLF1_ao_03.mp4") == "unS0-TLF1_ao"
    rows = [(f"real_videos/v{i}_0{k}.mp4", "single" if i % 2 else "t-bone", "train") for i in range(20) for k in (0, 1)]
    rows += [("real_videos/v0_02.mp4", "single", "test"), ("real_videos/x_00.mp4", "single", "test")]
    meta = pd.DataFrame(rows, columns=["path", "type", "split_geo_aware"])
    meta["source"] = meta.path.map(source_of)
    meta["split"] = split_sources(meta, 0.25, 0)
    used = meta[meta.split != "dropped"]
    assert used.groupby("source").split.nunique().max() == 1
    assert set(meta.split[meta.source == "v0"]) == {"dropped", "test"}
    assert (meta.split == "val").any() and (meta.split == "test").sum() == 2


def test_main_pipeline_never_imports_the_experiment():
    """System 3 is an experiment: only its own files may import it."""
    experiment = {p.stem for p in SRC.glob("collision_*.py")} | {"inspect_accidents"}
    offenders = []
    backend = list((SRC.parent.parent / "backend" / "src").glob("*.py"))
    assert len(backend) > 20  # the folder was found
    for path in [*SRC.glob("*.py"), *backend]:
        if path.stem in experiment:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            offenders += [(path.name, n) for n in names if n.split(".")[0] in experiment]
    assert offenders == []


def test_balanced_pick_takes_all_of_the_rare_types():
    meta = pd.DataFrame({"type": ["a"] * 3 + ["b"] * 20 + ["c"] * 50})
    assert meta.loc[balanced_pick(meta, 30, 0)].type.value_counts().to_dict() == {"a": 3, "b": 13, "c": 14}
