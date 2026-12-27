"""Stage 5: score the detector on the test images against the hand-labelled boxes.

    python ML/src/evaluate.py

Writes ML/results/metrics.csv, ML/results/summary.md and ML/results/annotated/.
"""
import contextlib
import csv
import io
import json
import platform
import random
import time

import cv2
import numpy as np
import torch
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from ultralytics import __version__ as ultralytics_version

from detect import CONF, NMS_IOU, ROOT, WEIGHTS, Detector, draw, read_image, to_detections
from matching import iou, match
from vehicle_groups import COCO_TO_GROUP, GROUPS, group_of, normalize

SAMPLES = ROOT / "data" / "samples"
RESULTS = ROOT / "results"
MAP_CONF, MAP_NMS_IOU = 0.001, 0.7  # Ultralytics validation defaults
MATCH_IOU = 0.5
WARMUP = 10
EVAL_IMGSZ = 1280  # Part A's reported size
COMPARE_GROUPS = list(COCO_TO_GROUP.values())


def load_truth():
    data = json.loads((SAMPLES / "UVH-26-MV-Val.json").read_text(encoding="utf-8"))
    paths = sorted((SAMPLES / "images").glob("*.png"))
    by_name = {im["file_name"]: im for im in data["images"]}
    images = [by_name[p.name] for p in paths]
    class_names = {c["id"]: c["name"] for c in data["categories"]}
    truths = {im["id"]: [] for im in images}
    for a in data["annotations"]:
        if a["image_id"] in truths:
            x, y, w, h = a["bbox"]
            name = class_names[a["category_id"]]
            truths[a["image_id"]].append(
                {"class": name, "group": group_of(name), "box": [x, y, x + w, y + h]})
    return paths, images, class_names, truths


# ---------------------------------------------------------------- COCO-style AP
def coco_ap(images, truths, preds, categories, key):
    """AP per category with pycocotools. key is "class" or "group"; matching is by name."""
    cat_id = {normalize(name): i for i, name in enumerate(categories, 1)}
    annotations, results = [], []
    for im in images:
        for t in truths[im["id"]]:
            if normalize(t[key]) in cat_id:
                x1, y1, x2, y2 = t["box"]
                annotations.append({"id": len(annotations) + 1, "image_id": im["id"],
                                    "category_id": cat_id[normalize(t[key])], "iscrowd": 0,
                                    "bbox": [x1, y1, x2 - x1, y2 - y1], "area": (x2 - x1) * (y2 - y1)})
        for p in preds[im["id"]]:
            if normalize(p[key]) in cat_id:
                x1, y1, x2, y2 = p["box"]
                results.append({"image_id": im["id"], "category_id": cat_id[normalize(p[key])],
                                "bbox": [x1, y1, x2 - x1, y2 - y1], "score": p["conf"]})
    with contextlib.redirect_stdout(io.StringIO()):
        gt = COCO()
        gt.dataset = {"info": {}, "images": images, "annotations": annotations,
                      "categories": [{"id": i, "name": n} for i, n in enumerate(categories, 1)]}
        gt.createIndex()
        scorer = COCOeval(gt, gt.loadRes(results), "bbox")
        scorer.evaluate()
        scorer.accumulate()
    precision = scorer.eval["precision"]  # [iou, recall, category, area, max_dets]
    table = {}
    for k, name in enumerate(categories):
        p = precision[:, :, k, 0, -1]
        if (p > -1).any():  # categories with no real object here are left out
            table[name] = (float(p[0].mean()), float(p.mean()))
    return table


def mean_ap(table):
    return tuple(float(np.mean([v[i] for v in table.values()])) for i in (0, 1))


# ------------------------------------------------- precision / recall at CONF
def precision_recall(images, truths, preds, groups, iou_thres=MATCH_IOU):
    counts = {g: {"tp": 0, "pred": 0, "real": 0} for g in groups}
    for im in images:
        p = [d for d in preds[im["id"]] if d["group"] in counts]
        t = [d for d in truths[im["id"]] if d["group"] in counts]
        for d in p:
            counts[d["group"]]["pred"] += 1
        for d in t:
            counts[d["group"]]["real"] += 1
        for i, _ in match(p, t, iou_thres):
            counts[p[i]["group"]]["tp"] += 1
    for c in counts.values():
        c["precision"] = c["tp"] / c["pred"] if c["pred"] else None
        c["recall"] = c["tp"] / c["real"] if c["real"] else None
    return counts


def duplicate_boxes(images, preds):
    """Boxes overlapping a more confident box of the same group (two classes, one vehicle)."""
    duplicates = 0
    for im in images:
        kept = []
        for d in sorted(preds[im["id"]], key=lambda d: -d["conf"]):
            if any(k["group"] == d["group"] and iou(k["box"], d["box"]) > MATCH_IOU for k in kept):
                duplicates += 1
            else:
                kept.append(d)
    return duplicates


# ------------------------------------------------------------------ inference
def predict_all(detector, frames, images, conf, nms_iou, **kwargs):
    results = detector.raw(frames, conf=conf, iou=nms_iou, **kwargs)
    return {im["id"]: results_to_dicts(r) for im, r in zip(images, results)}


def results_to_dicts(result):
    if "Two-wheeler" in result.names.values():
        return to_detections(result)
    out = []  # COCO model
    for box, conf, cls in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(),
                              result.boxes.cls.tolist()):
        name = result.names[int(cls)]
        if name in COCO_TO_GROUP:
            out.append({"class": name, "group": COCO_TO_GROUP[name], "conf": conf, "box": box})
    return out


def speed_ms(detector, frames, **kwargs):
    """Mean ms per image, one at a time, including resize and NMS, excluding disk read."""
    for frame in frames[:WARMUP]:
        detector.raw([frame], **kwargs)
    times = []
    for frame in frames:
        start = time.perf_counter()
        detector.raw([frame], **kwargs)
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        times.append((time.perf_counter() - start) * 1000)
    return float(np.mean(times))


# -------------------------------------------------------------------- outputs
def fmt(x):
    return "n/a" if x is None else f"{x:.3f}"


def md_table(header, body):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in body]
    return "\n".join(lines)


def save_annotated(paths, images, truths, preds, missed):
    out_dir = RESULTS / "annotated"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.jpg"):
        old.unlink()
    order = sorted(range(len(images)), key=lambda i: (-len(missed[images[i]["id"]]), paths[i].name))
    worst, others = order[:5], random.Random(42).sample(order[5:], 5)
    saved = []
    for tag, indices in (("worst", worst), ("sample", others)):
        for rank, i in enumerate(indices, 1):
            image_id = images[i]["id"]
            canvas = draw(read_image(paths[i]), preds[image_id])
            for t in missed[image_id]:
                x1, y1, x2, y2 = (int(round(v)) for v in t["box"])
                cv2.rectangle(canvas, (x1, y1), (x2, y2), (255, 255, 255), 3)
                cv2.putText(canvas, f"MISSED {t['class']}", (x1, min(y2 + 16, canvas.shape[0] - 4)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA)
            target = out_dir / f"{tag}{rank}_{paths[i].stem}.jpg"
            cv2.imwrite(str(target), canvas)
            if tag == "worst":
                saved.append((target.relative_to(ROOT).as_posix(), paths[i].name,
                              len(missed[image_id]), len(truths[image_id])))
    return saved


def main():
    paths, images, class_names, truths = load_truth()
    frames = [read_image(p) for p in paths]
    classes = [class_names[i] for i in sorted(class_names)]

    detector = Detector(WEIGHTS, imgsz=EVAL_IMGSZ)
    model_names = {normalize(n) for n in detector.model.names.values()}
    if model_names != {normalize(n) for n in classes}:
        raise ValueError(f"Model and label class names differ: {model_names} vs {classes}")
    coco = Detector(ROOT / "models" / "yolo11s.pt", imgsz=EVAL_IMGSZ)
    coco_ids = [i for i, n in coco.model.names.items() if n in COCO_TO_GROUP]

    low = predict_all(detector, frames, images, MAP_CONF, MAP_NMS_IOU)
    op = predict_all(detector, frames, images, CONF, NMS_IOU)
    coco_low = predict_all(coco, frames, images, MAP_CONF, MAP_NMS_IOU, classes=coco_ids)
    coco_op = predict_all(coco, frames, images, CONF, NMS_IOU, classes=coco_ids)
    ms = speed_ms(detector, frames)
    coco_ms = speed_ms(coco, frames, classes=coco_ids)

    # Extra check: the model card says training used 640 px.
    small = Detector(WEIGHTS, imgsz=640)
    low_640 = predict_all(small, frames, images, MAP_CONF, MAP_NMS_IOU)
    op_640 = predict_all(small, frames, images, CONF, NMS_IOU)
    map_640 = mean_ap(coco_ap(images, truths, low_640, classes, "class"))
    per_group_640 = precision_recall(images, truths, op_640, GROUPS)
    ms_640 = speed_ms(small, frames)
    coco_small = Detector(ROOT / "models" / "yolo11s.pt", imgsz=640)
    coco_ap_640 = coco_ap(images, truths, predict_all(coco_small, frames, images, MAP_CONF, MAP_NMS_IOU,
                                                      classes=coco_ids), COMPARE_GROUPS, "group")
    group_ap_640 = coco_ap(images, truths, low_640, COMPARE_GROUPS, "group")

    per_class = coco_ap(images, truths, low, classes, "class")
    map50, map5095 = mean_ap(per_class)
    per_group = precision_recall(images, truths, op, GROUPS)
    total = {k: sum(c[k] for c in per_group.values()) for k in ("tp", "pred", "real")}

    group_ap = coco_ap(images, truths, low, COMPARE_GROUPS, "group")
    coco_group_ap = coco_ap(images, truths, coco_low, COMPARE_GROUPS, "group")
    uvh_cmp = precision_recall(images, truths, op, COMPARE_GROUPS)
    coco_cmp = precision_recall(images, truths, coco_op, COMPARE_GROUPS)
    tw_loose = [precision_recall(images, truths, p, ["two_wheeler"], 0.3)["two_wheeler"]["recall"]
                for p in (op, coco_op)]

    missed, unboxed = {}, 0
    for im in images:
        p, t = op[im["id"]], truths[im["id"]]
        found = {j for _, j in match(p, t, MATCH_IOU)}
        missed[im["id"]] = [t[j] for j in range(len(t)) if j not in found]
        unboxed += len(t) - len(match(p, t, MATCH_IOU, same_group=False))
    n_missed = sum(len(m) for m in missed.values())
    duplicates = duplicate_boxes(images, op)
    worst = save_annotated(paths, images, truths, op, missed)

    gpu = torch.cuda.get_device_properties(0) if torch.cuda.is_available() else None
    env = {
        "OS": f"{platform.system()} {platform.release()} ({platform.version()})",
        "Python": platform.python_version(),
        "GPU": gpu.name if gpu else "none",
        "VRAM": f"{gpu.total_memory / 2**20:.0f} MiB" if gpu else "none",
        "torch / CUDA": f"{torch.__version__} / {torch.version.cuda}",
        "ultralytics": ultralytics_version,
        "image size used": f"{detector.imgsz} (long side), batch {detector.batch}, FP16 {'on' if gpu else 'off'}",
        "test images": len(images),
        "real objects": total["real"],
    }

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "model", "name", "metric", "value"])
        w.writerow(["overall", "UVH-26", "all classes", "mAP50", map50])
        w.writerow(["overall", "UVH-26", "all classes", "mAP50-95", map5095])
        w.writerow(["overall", "UVH-26", "all classes", "mAP50 at imgsz 640", map_640[0]])
        w.writerow(["overall", "UVH-26", "all classes", "mAP50-95 at imgsz 640", map_640[1]])
        for name, (a50, a) in per_class.items():
            w.writerow(["per_class", "UVH-26", name, "AP50", a50])
            w.writerow(["per_class", "UVH-26", name, "AP50-95", a])
        for section, table in (("per_group", per_group), ("per_group at imgsz 640", per_group_640)):
            for g, c in table.items():
                for metric in ("precision", "recall", "real", "pred", "tp"):
                    w.writerow([section, "UVH-26", g, metric, c[metric]])
        for label, ap in (("UVH-26", group_ap_640), ("COCO yolo11s", coco_ap_640)):
            for g, (a50, a) in ap.items():
                w.writerow(["comparison at imgsz 640", label, g, "AP50", a50])
                w.writerow(["comparison at imgsz 640", label, g, "AP50-95", a])
        w.writerow(["speed", "UVH-26", "all", "ms_per_image at imgsz 640", ms_640])
        for label, table, ap in (("UVH-26", uvh_cmp, group_ap), ("COCO yolo11s", coco_cmp, coco_group_ap)):
            for g, c in table.items():
                for metric in ("precision", "recall"):
                    w.writerow(["comparison", label, g, metric, c[metric]])
                if g in ap:
                    w.writerow(["comparison", label, g, "AP50", ap[g][0]])
                    w.writerow(["comparison", label, g, "AP50-95", ap[g][1]])
        w.writerow(["speed", "UVH-26", "all", "ms_per_image", ms])
        w.writerow(["speed", "COCO yolo11s", "all", "ms_per_image", coco_ms])
        w.writerow(["errors", "UVH-26", "all", "missed_vehicles", n_missed])
        w.writerow(["errors", "UVH-26", "all", "missed_with_no_box_of_any_group", unboxed])
        w.writerow(["errors", "UVH-26", "all", "duplicate_boxes", duplicates])

    group_rows = [[g, c["real"], c["pred"], c["tp"], fmt(c["precision"]), fmt(c["recall"])]
                  for g, c in per_group.items()]
    precision_all, recall_all = total["tp"] / total["pred"], total["tp"] / total["real"]
    group_rows.append(["**all**", total["real"], total["pred"], total["tp"], fmt(precision_all), fmt(recall_all)])

    cmp_rows = []
    for g in COMPARE_GROUPS:
        a, b = group_ap.get(g, (None, None)), coco_group_ap.get(g, (None, None))
        cmp_rows.append([g, uvh_cmp[g]["real"],
                         f"{fmt(uvh_cmp[g]['precision'])} / {fmt(coco_cmp[g]['precision'])}",
                         f"{fmt(uvh_cmp[g]['recall'])} / {fmt(coco_cmp[g]['recall'])}",
                         f"{fmt(a[0])} / {fmt(b[0])}", f"{fmt(a[1])} / {fmt(b[1])}"])

    real_per_class = {}
    for t in (t for ts in truths.values() for t in ts):
        real_per_class[normalize(t["class"])] = real_per_class.get(normalize(t["class"]), 0) + 1
    class_rows = [[n, real_per_class[normalize(n)], fmt(a50), fmt(a)] for n, (a50, a) in per_class.items()]

    rows_640 = [[g, c["real"], fmt(c["precision"]), fmt(c["recall"])] for g, c in per_group_640.items()]
    total_640 = {k: sum(c[k] for c in per_group_640.values()) for k in ("tp", "pred", "real")}
    rows_640.append(["**all**", total_640["real"], fmt(total_640["tp"] / total_640["pred"]),
                     fmt(total_640["tp"] / total_640["real"])])
    cmp_rows_640 = [[g, f"{fmt(group_ap_640[g][0])} / {fmt(coco_ap_640[g][0])}",
                     f"{fmt(group_ap_640[g][1])} / {fmt(coco_ap_640[g][1])}"]
                    for g in COMPARE_GROUPS if g in group_ap_640]

    summary = "\n\n".join([
        "# Raahi.ai - vehicle detection results",
        "Generated by `python ML/src/evaluate.py`. Model: UVH-26 MV YOLOv11-S.",
        "\n".join(f"- {k}: {v}" for k, v in env.items()),
        "## Overall (conf 0.001, NMS IoU 0.7)",
        f"- mAP50: **{map50:.3f}**\n- mAP50-95: **{map5095:.3f}**\n"
        f"- Averaged over the {len(per_class)} classes that appear in these images",
        f"## Per group (conf {CONF}, NMS IoU {NMS_IOU}, match IoU {MATCH_IOU})",
        md_table(["group", "real objects", "predicted", "correct", "precision", "recall"], group_rows),
        "## Against COCO yolo11s (each cell: UVH-26 / COCO)",
        md_table(["group", "real", "precision", "recall", "AP50", "AP50-95"], cmp_rows),
        "COCO has no auto-rickshaw class. UVH-26 two-wheeler boxes include the rider, "
        "while COCO's motorcycle class covers the bike only, so COCO is penalised on two_wheeler. "
        f"Two-wheeler recall with a looser match IoU of 0.3: UVH-26 {fmt(tw_loose[0])}, COCO {fmt(tw_loose[1])}.",
        "## Speed",
        f"- UVH-26: {ms:.1f} ms per image\n- COCO yolo11s: {coco_ms:.1f} ms per image\n"
        f"- One image at a time after {WARMUP} warm-up images; includes resize and NMS, not disk reading",
        "## Errors",
        f"- Missed vehicles: {n_missed} of {total['real']} (no correct-group box at IoU {MATCH_IOU})\n"
        f"- Of those, {unboxed} had no box of any group; the rest were boxed but given the wrong group\n"
        f"- Duplicate boxes (same group, same place): {duplicates} of {total['pred']} predictions",
        "## Extra check: imgsz 640 (the size used in training)",
        f"- mAP50 {map_640[0]:.3f}, mAP50-95 {map_640[1]:.3f}, {ms_640:.1f} ms per image",
        md_table(["group", "real objects", "precision", "recall"], rows_640),
        md_table(["group (UVH-26 / COCO)", "AP50", "AP50-95"], cmp_rows_640),
        "## AP per class",
        md_table(["class", "real objects", "AP50", "AP50-95"], class_rows),
        "## 5 images with the most missed vehicles",
        md_table(["annotated image", "source", "missed", "real"], worst),
    ])
    (RESULTS / "summary.md").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
