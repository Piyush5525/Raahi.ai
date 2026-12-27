"""Stage 4: detect vehicles in an image, a folder of images, or a video.

    python ML/src/detect.py ML/data/samples/images --out ML/results/detect

Writes annotated media plus detections.csv. For images the "frame" column is
the file name; for video it is the frame number, starting at 0.
"""
import argparse
import csv
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO

from group_nms import dedupe_result
from vehicle_groups import group_of

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / "models" / "UVH-26-MV-YOLOv11-S.pt"
IMGSZ = 960  # provisional default
CONF = 0.25
NMS_IOU = 0.5  # Ultralytics predict default
BATCH = 4
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv"}
CSV_COLUMNS = ["frame", "class", "group", "confidence", "x1", "y1", "x2", "y2"]
COLORS = {  # BGR
    "car": (255, 160, 0), "two_wheeler": (0, 220, 0), "auto": (0, 220, 255), "bus": (0, 0, 255),
    "truck": (200, 0, 200), "van": (255, 255, 0), "bicycle": (180, 105, 255), "other": (160, 160, 160),
}


class Detector:
    """YOLO wrapper that shrinks the workload if the GPU runs out of memory."""

    def __init__(self, weights=WEIGHTS, imgsz=IMGSZ, batch=BATCH):
        self.model = YOLO(weights)
        self.imgsz, self.batch = imgsz, batch
        self.device = 0 if torch.cuda.is_available() else "cpu"

    def raw(self, images, conf=CONF, iou=NMS_IOU, **kwargs):
        """One Ultralytics result per image (images are BGR arrays)."""
        while True:
            try:
                results = []
                for i in range(0, len(images), self.batch):
                    chunk = images[i:i + self.batch]
                    results += [r.cpu() for r in self.model.predict(
                        chunk, imgsz=self.imgsz, conf=conf, iou=iou, device=self.device,
                        quantize=16 if self.device == 0 else None,  # FP16 ("half") on GPU
                        batch=len(chunk), verbose=False, **kwargs)]
                return results
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                if self.batch > 1:
                    self.batch = 1
                    print("GPU out of memory: falling back to batch 1")
                elif self.imgsz > 960:
                    self.imgsz = 960
                    print("GPU out of memory: falling back to imgsz 960")
                else:
                    raise


def to_detections(result):
    """Ultralytics result -> list of dicts with class, group, conf and box."""
    detections = []
    for box, conf, cls in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(),
                              result.boxes.cls.tolist()):
        name = result.names[int(cls)]
        detections.append({"class": name, "group": group_of(name), "conf": conf, "box": box})
    return detections


def draw(image, detections):
    out = image.copy()
    for d in detections:
        x1, y1, x2, y2 = (int(round(v)) for v in d["box"])
        color = COLORS[d["group"]]
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        label = f"{d['class']} {d['conf']:.2f}"
        cv2.putText(out, label, (x1, max(y1 - 4, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
    return out


def rows(frame, detections):
    return [[frame, d["class"], d["group"], round(d["conf"], 4), *(round(v, 1) for v in d["box"])]
            for d in detections]


def read_image(path):
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError(f"Cannot read image: {path}")
    return image


def run_images(detector, paths, out_dir, writer):
    for i in range(0, len(paths), BATCH):
        chunk = paths[i:i + BATCH]
        images = [read_image(p) for p in chunk]
        for path, image, result in zip(chunk, images, detector.raw(images)):
            detections = to_detections(dedupe_result(result))
            writer.writerows(rows(path.name, detections))
            cv2.imwrite(str(out_dir / f"{path.stem}_det.jpg"), draw(image, detections))


def run_video(detector, path, out_dir, writer):
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"Cannot open video: {path}")
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    video = cv2.VideoWriter(str(out_dir / f"{path.stem}_det.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    index = 0
    while True:
        frames = []
        while len(frames) < BATCH:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
        if not frames:
            break
        for frame, result in zip(frames, detector.raw(frames)):
            detections = to_detections(dedupe_result(result))
            writer.writerows(rows(index, detections))
            video.write(draw(frame, detections))
            index += 1
    capture.release()
    video.release()
    print(f"{index} frames processed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", type=Path, help="image, folder of images, or video")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "detect")
    args = parser.parse_args()

    source, suffix = args.input, args.input.suffix.lower()
    if source.is_dir():
        images = sorted(p for p in source.iterdir() if p.suffix.lower() in IMAGE_EXTS)
        if not images:
            parser.error(f"no images in {source}")
    elif source.is_file() and suffix in IMAGE_EXTS | VIDEO_EXTS:
        images = [source] if suffix in IMAGE_EXTS else None
    else:
        parser.error(f"not an image, folder or video: {source}")

    args.out.mkdir(parents=True, exist_ok=True)
    detector = Detector()
    with open(args.out / "detections.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_COLUMNS)
        if images is None:
            run_video(detector, source, args.out, writer)
        else:
            run_images(detector, images, args.out, writer)
    print(f"Saved to {args.out}")


if __name__ == "__main__":
    main()
