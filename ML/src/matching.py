"""Match predicted boxes to real (ground-truth) boxes. Boxes are x1, y1, x2, y2."""


def iou(a, b):
    """Intersection over union: 1 = identical boxes, 0 = no overlap."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union


def match(preds, truths, iou_thres=0.5, same_group=True):
    """Greedy one-to-one matching, most confident prediction first.

    preds:  dicts with "box", "group", "conf"
    truths: dicts with "box", "group"
    Returns a list of (pred_index, truth_index) pairs.
    """
    pairs, used = [], set()
    for i in sorted(range(len(preds)), key=lambda k: -preds[k]["conf"]):
        best, best_iou = None, iou_thres
        for j, truth in enumerate(truths):
            if j in used or (same_group and truth["group"] != preds[i]["group"]):
                continue
            overlap = iou(preds[i]["box"], truth["box"])
            if overlap >= best_iou:
                best, best_iou = j, overlap
        if best is not None:
            used.add(best)
            pairs.append((i, best))
    return pairs
