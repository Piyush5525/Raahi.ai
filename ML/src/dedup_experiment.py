"""Part B stage 1: compare ways of removing duplicate boxes on the 100 test images."""
import csv

from detect import CONF, ROOT, WEIGHTS, Detector, read_image, to_detections
from evaluate import MATCH_IOU, duplicate_boxes, fmt, load_truth, md_table, precision_recall
from group_nms import dedupe_result
from matching import iou
from vehicle_groups import GROUPS

SIZES = [640, 960, 1280]
MAX_RECALL_LOSS = 0.01  # 1 percentage point
# name -> (Ultralytics arguments, apply group NMS afterwards)
VARIANTS = {
    "current": ({"iou": 0.5}, False),
    "agnostic 0.5": ({"iou": 0.5, "agnostic_nms": True}, False),
    "agnostic 0.7": ({"iou": 0.7, "agnostic_nms": True}, False),
    "group NMS 0.5": ({"iou": 0.5}, True),
}


def any_group_overlaps(images, preds):
    """Boxes overlapping a more confident box of ANY group (IoU > 0.5)."""
    count = 0
    for im in images:
        kept = []
        for d in sorted(preds[im["id"]], key=lambda d: -d["conf"]):
            if any(iou(k["box"], d["box"]) > MATCH_IOU for k in kept):
                count += 1
            else:
                kept.append(d)
    return count


def score(images, truths, preds):
    groups = precision_recall(images, truths, preds, GROUPS)
    tp, pred, real = (sum(c[k] for c in groups.values()) for k in ("tp", "pred", "real"))
    return {
        "boxes": pred,
        "duplicates": duplicate_boxes(images, preds),
        "any_overlaps": any_group_overlaps(images, preds),
        "P all": tp / pred, "R all": tp / real,
        "P two_wheeler": groups["two_wheeler"]["precision"], "R two_wheeler": groups["two_wheeler"]["recall"],
        "P auto": groups["auto"]["precision"], "R auto": groups["auto"]["recall"],
    }


def choose(table):
    """The variant removing most duplicates at every size within the recall limit, or None.

    table maps (size, variant) to a score dict.
    """
    ok = {}
    for variant in VARIANTS:
        if variant == "current":
            continue
        removed, safe = 0, True
        for size in SIZES:
            base, new = table[size, "current"], table[size, variant]
            removed += base["duplicates"] - new["duplicates"]
            safe &= all(base[k] - new[k] <= MAX_RECALL_LOSS + 1e-9 for k in ("R two_wheeler", "R auto"))
        if safe and removed > 0:
            ok[variant] = removed
    return max(ok, key=ok.get) if ok else None


def main():
    paths, images, _, truths = load_truth()
    frames = [read_image(p) for p in paths]
    table = {}
    for size in SIZES:
        detector = Detector(WEIGHTS, imgsz=size)
        for variant, (args, grouped) in VARIANTS.items():
            results = detector.raw(frames, conf=CONF, **args)
            if grouped:
                results = [dedupe_result(r) for r in results]
            preds = {im["id"]: to_detections(r) for im, r in zip(images, results)}
            table[size, variant] = score(images, truths, preds)
        if detector.imgsz != size:
            raise RuntimeError(f"GPU ran out of memory at imgsz {size}; comparison would be invalid")

    columns = list(next(iter(table.values())))
    with open(ROOT / "results" / "duplicate_fix.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["imgsz", "variant", *columns])
        for (size, variant), s in table.items():
            writer.writerow([size, variant, *(s[c] for c in columns)])

    body = [[size, variant, *(s[c] if isinstance(s[c], int) else fmt(s[c]) for c in columns)]
            for (size, variant), s in table.items()]
    choice = choose(table)
    text = "\n\n".join([
        "# Duplicate-box fix (100 test images, conf 0.25)",
        md_table(["imgsz", "variant", *columns], body),
        "duplicates = boxes overlapping (IoU > 0.5) a more confident box of the same group. "
        "Group NMS at 0.5 makes this 0 by definition, so judge it on precision and recall. "
        "any_overlaps also counts overlaps between different groups, some of which are real neighbours.",
        f"Choice: **{choice or 'none meets the rule'}**",
    ])
    (ROOT / "results" / "duplicate_fix.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
