"""System 3 stage 1: which clips are used. Exclusions, splits without source leakage, the pilot set.

    python ML/src/collision_data.py     # writes ML/data/collision/splits.csv and ML/results/collision/exclusions.md

The geo-aware test split is listed here and never read again in the pilot.
"""
import hashlib
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "accident"
WORK = ROOT / "data" / "collision"
OUT = ROOT / "results" / "collision"
CFG = yaml.safe_load((ROOT / "config" / "collision.yaml").read_text(encoding="utf-8"))


def source_of(path):
    """The source video: the file name without its _NN clip number."""
    return Path(path).stem.rsplit("_", 1)[0]


def video_facts(path):
    capture = cv2.VideoCapture(str(path))
    fps, frames = capture.get(cv2.CAP_PROP_FPS), capture.get(cv2.CAP_PROP_FRAME_COUNT)
    capture.release()
    return fps, frames


def exclusion_reason(row, mismatch_s, end_margin_s):
    if not row.real_fps > 0 or not row.real_frames > 0:
        return "video cannot be read"
    if abs(row.accident_time - row.accident_frame / row.real_fps) > mismatch_s:
        return "time and frame labels disagree"
    if row.accident_time > row.real_frames / row.real_fps - end_margin_s:
        return "accident at the very end"
    return ""


def split_sources(meta, val_share, seed):
    """train / val / test per row. Test is the geo-aware test part, untouched.

    A source video that also appears in test is dropped from training. Validation takes whole
    sources from the training part, per collision type.
    """
    test_sources = set(meta.source[meta.split_geo_aware == "test"])
    split = pd.Series("train", index=meta.index)
    split[meta.split_geo_aware == "test"] = "test"
    split[(meta.split_geo_aware == "train") & meta.source.isin(test_sources)] = "dropped"
    train = meta[split == "train"]
    kind_of = train.groupby("source").type.first()
    rng = np.random.default_rng(seed)
    val = []
    for kind in sorted(kind_of.unique()):
        names = np.array(sorted(kind_of[kind_of == kind].index))
        val += list(rng.permutation(names)[:round(len(names) * val_share)])
    split[(split == "train") & meta.source.isin(val)] = "val"
    return split


def balanced_pick(meta, total, seed):
    """Index of `total` rows with types as equal as the rarest types allow."""
    counts = meta.type.value_counts().sort_values(kind="stable")
    take, left = {}, total
    for i, (kind, n) in enumerate(counts.items()):
        take[kind] = min(n, left // (len(counts) - i))
        left -= take[kind]
    return [i for kind in sorted(take) for i in meta[meta.type == kind].sample(take[kind], random_state=seed).index]


def check_leakage(meta):
    """Raises if a source video, or an identical file, is in two splits."""
    used = meta[meta.split.isin(["train", "val", "test"])]
    shared = used.groupby("source").split.nunique()
    if (shared > 1).any():
        raise SystemExit(f"LEAKAGE: sources in two splits: {list(shared[shared > 1].index)}")
    digests = used.path.map(lambda p: hashlib.md5((DATA / p).read_bytes()).hexdigest())
    copies = used.groupby(digests).split.nunique()
    return int((copies > 1).sum()), digests


def main():
    meta = pd.read_csv(DATA / "metadata-real.csv")
    missing = [p for p in meta.path if not (DATA / p).exists()]
    if missing:
        raise SystemExit(f"{len(missing)} videos missing; run ML/src/collision_download.py")
    facts = [video_facts(DATA / p) for p in meta.path]
    meta["real_fps"], meta["real_frames"] = [f[0] for f in facts], [f[1] for f in facts]
    meta["source"] = meta.path.map(source_of)
    meta["excluded"] = [exclusion_reason(r, CFG["label_mismatch_s"], CFG["end_margin_s"])
                        for r in meta.itertuples()]
    meta["split"] = split_sources(meta, CFG["val_share"], CFG["seed"])

    # identical files across splits: found by content, then removed from the training side
    _, digests = check_leakage(meta)
    test_digests = set(digests[meta.split[digests.index] == "test"])
    copied = digests[digests.isin(test_digests) & (meta.split[digests.index] != "test")].index
    meta.loc[copied, "split"] = "dropped"
    val_digests = set(digests[meta.split[digests.index] == "val"])
    meta.loc[digests[digests.isin(val_digests) & (meta.split[digests.index] == "train")].index, "split"] = "dropped"
    cross, _ = check_leakage(meta)
    if cross:
        raise SystemExit(f"LEAKAGE: {cross} identical files in two splits")

    meta["pilot"] = False
    pool = meta[(meta.split == "train") & (meta.excluded == "")]
    meta.loc[balanced_pick(pool, CFG["pilot_clips"], CFG["seed"]), "pilot"] = True

    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    meta.to_csv(WORK / "splits.csv", index=False)

    dropped = meta[meta.split == "dropped"]
    gone = meta[meta.excluded != ""]
    lines = ["# Excluded clips (System 3 pilot)", "",
             f"{len(gone)} of {len(meta)} real clips are excluded by the label rules.", "",
             "| reason | train | val | test |", "|---|---|---|---|"]
    for reason, group in gone.groupby("excluded"):
        lines.append(f"| {reason} | " + " | ".join(str((group.split == s).sum()) for s in ("train", "val", "test")) + " |")
    lines += ["", f"Also dropped from training (source video or identical file is in another split): {len(dropped)}",
              ""] + [f"- {r.path} (dropped, leakage)" for r in dropped.itertuples()]
    lines += ["", "## Every excluded clip", ""]
    lines += [f"- {r.path} [{r.split}]: {r.excluded} (time {r.accident_time:.2f} s, frame/fps "
              f"{r.accident_frame / r.real_fps if r.real_fps else float('nan'):.2f} s)" for r in gone.itertuples()]
    (OUT / "exclusions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    used = meta[meta.excluded == ""]
    print("excluded by reason:", gone.excluded.value_counts().to_dict(), "| dropped for leakage:", len(dropped))
    print("usable clips per split:", used.split.value_counts().to_dict(), "| pilot:", int(meta.pilot.sum()))
    print(pd.crosstab(used.type, used.split))
    print("pilot types:", meta[meta.pilot].type.value_counts().to_dict())
    print("sources in two splits: 0 | identical files in two splits: 0")


if __name__ == "__main__":
    main()
