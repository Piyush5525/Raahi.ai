"""Fetch one UVH-26 weights file and show its class names.

    python ML/src/download_weights.py        # YOLOv11-S (57 MB)
    python ML/src/download_weights.py X      # YOLOv11-X (342 MB)
"""
import shutil
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"


def main(size="S"):
    name = f"UVH-26-MV-YOLOv11-{size}.pt"
    target = MODELS / name
    MODELS.mkdir(exist_ok=True)
    if not target.exists():
        tmp = MODELS / "_download"
        path = hf_hub_download("iisc-aim/UVH-26", f"weights/YOLOv11-{size}/{name}", local_dir=tmp)
        shutil.move(path, target)
        shutil.rmtree(tmp)
    print(target, target.stat().st_size, "bytes")
    print(YOLO(target).names)


if __name__ == "__main__":
    main(*sys.argv[1:])
