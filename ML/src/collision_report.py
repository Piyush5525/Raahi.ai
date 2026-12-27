"""System 3 stage 4: validation results only. Writes ML/results/collision_pilot.md.

    python ML/src/collision_report.py
"""
import json

import numpy as np
import pandas as pd

from collision_data import CFG, OUT, ROOT, WORK
from collision_metrics import (IGNORE, INCIDENT, NORMAL, auc, average_precision, best_f1_threshold,
                               clip_outcome, events, precision_recall)
from collision_train import MODELS, SCORES, SIZES, clip_name

NAMES = {"normal": "Baseline 1: always normal", "motion": "Baseline 2: sudden motion change",
         "A": "Model A: GRU, whole frame", "B": "Model B: GRU, whole + tiles",
         "A1": "One frame, whole (no GRU)", "B1": "One frame, whole + tiles (no GRU)"}
FA_LIMITS = (60, 12)  # false alarm events per hour, for comparing detection at an equal cost


def outcomes(val, scores, threshold, info):
    rows = []
    for clip, group in val.groupby("clip", sort=True):
        out = clip_outcome(group.end.tolist(), group.label.tolist(), (scores[group.index] >= threshold).tolist(),
                           info.loc[clip].accident_time, CFG["event_merge_s"])
        rows.append({"clip": clip, **out})
    return pd.DataFrame(rows).join(info[["type", "day_time", "quality"]], on="clip")


def fa_per_hour(o):
    hours = o.normal_s.sum() / 3600
    return o.false_events.sum() / hours if hours else float("nan")


def evaluate(table, scores, info, mine):
    """One scoring of every window (a model and seed, or a baseline)."""
    val = table[table.split == "val"]
    labelled = val[val.label != IGNORE]
    y, s = labelled.label.to_numpy(), scores[labelled.index]
    threshold = float("inf") if not scores.any() else best_f1_threshold(y, s)
    precision, recall = precision_recall(y, s, threshold)
    o = outcomes(val, scores, threshold, info)
    seen = o[o.has_incident_window]
    result = {"threshold": threshold, "precision": precision, "recall": recall,
              "ap": average_precision(y, s), "detected": int(seen.detected.sum()), "accidents": len(seen),
              "carried": int(seen.already_alarming.sum()), "delay": seen.delay_s.astype(float).median(),
              "fa_h": fa_per_hour(o), "false_events": int(o.false_events.sum()),
              "hours": o.normal_s.sum() / 3600, "outcomes": o}
    for limit in FA_LIMITS:  # lowest threshold that keeps false alarms under the limit
        result[f"at{limit}"] = 0.0
        for t in np.quantile(s, np.linspace(0, 1, 201)) if scores.any() else []:
            strict = outcomes(val, scores, t, info)
            if fa_per_hour(strict) <= limit:
                part = strict[strict.has_incident_window]
                result[f"at{limit}"] = max(result[f"at{limit}"], float(part.detected.mean()))
    within = [auc(g.label, scores[g.index]) for _, g in labelled.groupby("clip")]
    result["within"] = float(np.nanmean(within))
    result["within_clips"] = int(np.sum(~np.isnan(within)))

    # stricter operating point (added after the best-F1 point turned out to alarm almost always)
    strict_t = float("inf")
    for t in np.quantile(s, np.linspace(1, 0, 201)) if scores.any() else []:
        if fa_per_hour(outcomes(val, scores, t, info)) <= FA_LIMITS[0]:
            strict_t = t
    strict = outcomes(val, scores, strict_t, info)
    seen = strict[strict.has_incident_window]
    result.update({"s_outcomes": strict, "s_detected": int(seen.detected.sum()),
                   "s_delay": seen.delay_s.astype(float).median(), "s_fa_h": fa_per_hour(strict)})
    result["s_precision"], result["s_recall"] = precision_recall(y, s, strict_t)
    mine_windows = table[table.split == "mine"].groupby("clip")
    for name, t in (("mine", threshold), ("s_mine", strict_t)):
        result[name] = {clip: float((scores[g.index] >= t).mean()) for clip, g in mine_windows}
    return result


def spread(results, key, fmt="{:.2f}"):
    values = [r[key] for r in results]
    if all(np.isnan(v) for v in values):
        return "-"
    text = fmt.format(np.nanmean(values))
    if len(values) > 1:
        text += f" ({fmt.format(np.nanmin(values))}-{fmt.format(np.nanmax(values))})"
    return text


def main():
    table = pd.read_csv(SCORES / "windows.csv")
    meta = pd.read_csv(WORK / "splits.csv")
    info = meta.assign(clip=meta.path.map(clip_name)).set_index("clip")
    mine = sorted(table["clip"][table.split == "mine"].unique())

    all_results = {
        "normal": [evaluate(table, np.zeros(len(table)), info, mine)],
        "motion": [evaluate(table, table.motion.to_numpy(), info, mine)],
    }
    size = CFG["pilot_clips"]
    for kind in MODELS:
        all_results[kind] = [evaluate(table, np.load(SCORES / f"{kind}_seed{s}_n{size}.npy"), info, mine)
                             for s in CFG["model_seeds"]]

    val, train = table[table.split == "val"], table[table.split == "train"]
    first = all_results["A"][0]
    prevalence = (val.label[val.label != IGNORE] == INCIDENT).mean()
    lines = ["# System 3 pilot: validation results only", "",
             "Output means **possible collision, for an operator**. It never confirms an accident.",
             "The geo-aware test split has not been used. Thresholds were chosen on these same validation clips",
             "(best window F1), and early stopping used them too, so the numbers are optimistic.", "",
             f"- Validation: {val["clip"].nunique()} clips, {(val.label == NORMAL).sum()} normal windows, "
             f"{(val.label == INCIDENT).sum()} incident windows ({prevalence:.0%} of labelled), "
             f"{(val.label == IGNORE).sum()} ignored.",
             f"- Training: {train["clip"].nunique()} clips, {(train.label == NORMAL).sum()} normal and "
             f"{(train.label == INCIDENT).sum()} incident windows.",
             f"- False alarms are measured on **{first['hours']:.3f} hours** of footage before accidents.",
             "- Models show the mean over 3 seeds (lowest-highest).", "",
             "## Windows", "", "| model | precision | recall | PR-AUC |", "|---|---|---|---|"]
    for key, r in all_results.items():
        lines.append(f"| {NAMES[key]} | {spread(r, 'precision')} | {spread(r, 'recall')} | {spread(r, 'ap')} |")

    lines += ["", "## Accidents and false alarms (one alarm per event)", "",
              "| model | detected | median delay s | false alarms per hour | false alarm events | already alarming before |",
              "|---|---|---|---|---|---|"]
    for key, r in all_results.items():
        lines.append(f"| {NAMES[key]} | {spread(r, 'detected', '{:.0f}')} of {r[0]['accidents']} | "
                     f"{spread(r, 'delay', '{:.1f}')} | {spread(r, 'fa_h', '{:.0f}')} | "
                     f"{spread(r, 'false_events', '{:.0f}')} | {spread(r, 'carried', '{:.0f}')} |")

    lines += ["", f"**The best-F1 threshold is not usable.** {int((val.label == NORMAL).groupby(val['clip']).any().sum())} "
              "validation clips have footage before the accident, and at this threshold the models are already "
              "alarming in most of them.", "",
              "## Within one clip: are accident windows scored above earlier ones?", "",
              "Same camera, so camera or scene clues cannot help. 0.50 = no skill, 1.00 = perfect.", "",
              f"| model | mean over {first['within_clips']} clips |", "|---|---|"]
    for key, r in all_results.items():
        lines.append(f"| {NAMES[key]} | {spread(r, 'within')} |")

    lines += ["", f"## Stricter operating point: at most {FA_LIMITS[0]} false alarms per hour", "",
              "Added after seeing the best-F1 result; also chosen on validation.", "",
              "| model | precision | recall | detected | median delay s | false alarms per hour |",
              "|---|---|---|---|---|---|"]
    for key, r in all_results.items():
        lines.append(f"| {NAMES[key]} | {spread(r, 's_precision')} | {spread(r, 's_recall')} | "
                     f"{spread(r, 's_detected', '{:.0f}')} of {r[0]['accidents']} | {spread(r, 's_delay', '{:.1f}')} | "
                     f"{spread(r, 's_fa_h', '{:.0f}')} |")

    lines += ["", "## Share of accidents detected at an equal false-alarm limit", "",
              "| model | " + " | ".join(f"at most {n} per hour" for n in FA_LIMITS) + " |",
              "|---|" + "---|" * len(FA_LIMITS)]
    for key, r in all_results.items():
        lines.append(f"| {NAMES[key]} | " + " | ".join(spread(r, f"at{n}") for n in FA_LIMITS) + " |")

    lines += ["", f"## Share of accidents detected by group, at the stricter point (mean over seeds)", "",
              "| group | value | clips | " + " | ".join(("motion", *MODELS)) + " |",
              "|---|---|---|" + "---|" * (len(MODELS) + 1)]
    base = first["s_outcomes"]
    for column in ("type", "day_time", "quality"):
        for value in sorted(base[column].unique()):
            count = int(((base[column] == value) & base.has_incident_window).sum())
            cells = []
            for key in ("motion", *MODELS):
                rates = [o.detected[(o[column] == value) & o.has_incident_window].mean()
                         for o in (r["s_outcomes"] for r in all_results[key])]
                cells.append(f"{np.mean(rates):.2f}")
            lines.append(f"| {column} | {value} | {count} | " + " | ".join(cells) + " |")

    seconds = {name: table.end[table["clip"] == name].max() for name in mine}
    lines += ["", "## My clips (no accident labelled): share of windows in alarm", "",
              "Best-F1 threshold / stricter threshold.", "",
              "| clip | seconds | " + " | ".join(("motion", *MODELS)) + " |",
              "|---|---|" + "---|" * (len(MODELS) + 1)]
    for name in mine:
        cells = [" / ".join(f"{np.mean([r[point][name] for r in all_results[k]]):.0%}" for point in ("mine", "s_mine"))
                 for k in ("motion", *MODELS)]
        lines.append(f"| {name} | {seconds[name]:.0f} | " + " | ".join(cells) + " |")

    lines += ["", "## Learning curve: validation PR-AUC by number of training clips", "",
              "| clips | " + " | ".join(("A", "B")) + " |", "|---|---|---|"]
    log = json.loads((WORK / "train_log.json").read_text())
    for n in SIZES:
        lines.append(f"| {n} | " + " | ".join(
            spread([{"v": log["runs"][f"{k}_seed{s}_n{n}"]["best"]} for s in CFG["model_seeds"]], "v", "{:.3f}")
            for k in ("A", "B")) + " |")

    extract = json.loads((WORK / "extract_log.json").read_text())
    lines += ["", "## Cost", "",
              f"- Features: {extract['frames']} frames in {extract['seconds'] / 60:.1f} min, peak GPU memory "
              f"reserved {extract['peak_vram_mib']:.0f} MiB.",
              f"- Training all {len(log['runs'])} runs: {sum(r['seconds'] for r in log['runs'].values()) / 60:.1f} min, "
              f"peak {log['peak_vram_mib']:.0f} MiB."]
    (ROOT / "results" / "collision_pilot.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    # per-clip outcome of seed 0, kept for looking at failures
    for key in MODELS:
        all_results[key][0]["s_outcomes"].to_csv(WORK / f"outcomes_{key}.csv", index=False)


if __name__ == "__main__":
    main()
