"""Window labels and scoring for System 3. No video or model code here."""
import numpy as np

NORMAL, INCIDENT, IGNORE = 0, 1, -1


def windows(n_frames, fps, window_s, stride_s):
    """(first frame index, start time, end time) of every full window. End = time of its last frame."""
    size, step = round(window_s * fps), round(stride_s * fps)
    return [(i, i / fps, (i + size - 1) / fps) for i in range(0, n_frames - size + 1, step)]


def label(start, end, accident, normal_gap_s, after_s):
    if end <= accident - normal_gap_s:
        return NORMAL
    if end >= accident and start <= accident + after_s:  # contains it, or starts soon after it
        return INCIDENT
    return IGNORE


def average_precision(labels, scores):
    """Area under the precision-recall curve (step sum). Tied scores are taken together."""
    labels, scores = np.asarray(labels), np.asarray(scores, float)
    if labels.sum() == 0:
        return float("nan")
    order = np.argsort(-scores, kind="stable")
    labels, scores = labels[order], scores[order]
    last = np.r_[scores[1:] != scores[:-1], True]  # last row of each group of equal scores
    hits, total = np.cumsum(labels)[last], np.arange(1, len(labels) + 1)[last]
    recall = hits / labels.sum()
    return float(np.sum(np.diff(np.r_[0.0, recall]) * hits / total))


def auc(labels, scores):
    """Chance that an incident window scores above a normal one (ties count half). 0.5 = no skill."""
    labels, scores = np.asarray(labels), np.asarray(scores, float)
    positive, negative = scores[labels == INCIDENT], scores[labels == NORMAL]
    if not len(positive) or not len(negative):
        return float("nan")
    difference = positive[:, None] - negative[None, :]
    return float(((difference > 0) + 0.5 * (difference == 0)).mean())


def precision_recall(labels, scores, threshold):
    labels, alarm = np.asarray(labels) == 1, np.asarray(scores) >= threshold
    hit = int((labels & alarm).sum())
    precision = hit / alarm.sum() if alarm.sum() else float("nan")
    recall = hit / labels.sum() if labels.sum() else float("nan")
    return float(precision), float(recall)


def best_f1_threshold(labels, scores):
    best = (-1.0, float("inf"))
    for threshold in np.unique(scores):
        p, r = precision_recall(labels, scores, threshold)
        f1 = 2 * p * r / (p + r) if p + r > 0 else 0.0
        if f1 > best[0]:
            best = (f1, float(threshold))
    return best[1]


def events(ends, alarms, merge_s):
    """Alarm times grouped into events: (first, last) window end of each."""
    out = []
    for end, alarm in zip(ends, alarms):
        if not alarm:
            continue
        if out and end - out[-1][1] <= merge_s:
            out[-1][1] = end
        else:
            out.append([end, end])
    return [tuple(e) for e in out]


def clip_outcome(ends, labels, alarms, accident, merge_s):
    """One accident: detected, delay, false alarm events and the seconds they could occur in.

    ends/labels/alarms are per window, in time order, with accident times already known.
    """
    hit = [end for end, lab, alarm in zip(ends, labels, alarms) if lab == INCIDENT and alarm]
    normal = [(end, alarm) for end, lab, alarm in zip(ends, labels, alarms) if lab == NORMAL]
    false = events([e for e, _ in normal], [a for _, a in normal], merge_s)
    carried = bool(hit) and any(hit[0] - last <= merge_s for _, last in false)
    return {
        "has_incident_window": any(lab == INCIDENT for lab in labels),
        "detected": bool(hit),
        "delay_s": max(hit[0] - accident, 0.0) if hit else None,
        "already_alarming": carried,
        "false_events": len(false),
        "normal_s": max((e for e, _ in normal), default=0.0),
    }
