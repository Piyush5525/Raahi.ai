"""Part B stage 2: resolution, FPS, duration and camera stillness of every clip.

Camera motion is measured on background SIFT points only (detected vehicles are
masked out). Frames 0.5 s apart, and every sample against the first frame, are
matched, and one shift/rotate/zoom is fitted with RANSAC.
"""
import csv

import cv2
import numpy as np
import yaml

from detect import ROOT, VIDEO_EXTS, Detector

CLIPS = ROOT / "data" / "clips"
PREVIEWS = ROOT / "results" / "clip_previews"
SAMPLE_SECONDS = 0.5


def background_mask(detector, frame):
    mask = np.full(frame.shape[:2], 255, np.uint8)
    for x1, y1, x2, y2 in detector.raw([frame])[0].boxes.xyxy.int().tolist():
        mask[max(y1 - 10, 0):y2 + 10, max(x1 - 10, 0):x2 + 10] = 0
    return mask


def features(detector, frame):
    """SIFT points on the background of one frame."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.SIFT_create(4000).detectAndCompute(gray, background_mask(detector, frame))


def camera_shift(a, b, size):
    """Median pixel movement of the frame corners from frame a to b, or None if it cannot be fitted."""
    (points_a, desc_a), (points_b, desc_b) = a, b
    if desc_a is None or desc_b is None or len(desc_b) < 2:
        return None
    pairs = cv2.BFMatcher().knnMatch(desc_a, desc_b, k=2)
    good = [m for m, n in pairs if m.distance < 0.75 * n.distance]  # Lowe's ratio test
    if len(good) < 20:
        return None
    src = np.float32([points_a[m.queryIdx].pt for m in good])
    dst = np.float32([points_b[m.trainIdx].pt for m in good])
    matrix, inliers = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=2.0)
    if matrix is None or inliers.sum() < 20:
        return None
    w, h = size
    corners = np.float32([[0, 0], [w, 0], [0, h], [w, h]])
    return float(np.median(np.linalg.norm(corners @ matrix[:, :2].T + matrix[:, 2] - corners, axis=1)))


def check(detector, path):
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"Cannot open video: {path}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    width, height = (int(capture.get(k)) for k in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, round(fps * SAMPLE_SECONDS))
    samples, count = [], 0
    while True:
        ok, frame = capture.read()  # decode every frame so the count is real, not the header's
        if not ok:
            break
        if count % step == 0:
            samples.append(frame)
        count += 1
    capture.release()

    found = [features(detector, f) for f in samples]
    steps = [camera_shift(a, b, (width, height)) for a, b in zip(found, found[1:])]
    drift = [camera_shift(found[0], b, (width, height)) for b in found[1:]]
    good_steps = [s for s in steps if s is not None]
    good_drift = [s for s in drift if s is not None]
    cv2.imwrite(str(PREVIEWS / f"{path.stem}.jpg"), samples[len(samples) // 2])
    return {
        "clip": path.name, "width": width, "height": height, "fps": round(fps, 2), "frames": count,
        "duration_s": round(count / fps, 1),
        "median_step_shift_px": round(float(np.median(good_steps)), 2) if good_steps else None,
        "max_step_shift_px": round(max(good_steps), 2) if good_steps else None,
        "max_drift_from_start_px": round(max(good_drift), 2) if good_drift else None,
        "unmatched_steps": f"{len(steps) - len(good_steps)}/{len(steps)}",
    }


def main():
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    detector = Detector(imgsz=960)
    clips = sorted(p for p in CLIPS.iterdir() if p.suffix.lower() in VIDEO_EXTS)
    rows = [check(detector, p) for p in clips]
    config = ROOT / "config" / "clips.yaml"
    verdicts = yaml.safe_load(config.read_text(encoding="utf-8"))["clips"] if config.exists() else {}
    for row in rows:  # the verdict is a human judgement, kept in ML/config/clips.yaml
        entry = verdicts.get(row["clip"], {})
        row["verdict"] = entry.get("verdict", "not reviewed")
        row["reason"] = entry.get("reason", "")
    with open(ROOT / "results" / "clip_check.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
