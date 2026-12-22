"""Stage 2: fetch the one UVH-26 weights file we need and show its class names."""
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
REPO_FILE = "weights/YOLOv11-S/UVH-26-MV-YOLOv11-S.pt"
TARGET = MODELS / "UVH-26-MV-YOLOv11-S.pt"


def main():
    MODELS.mkdir(exist_ok=True)
    if not TARGET.exists():
        tmp = MODELS / "_download"
        path = hf_hub_download("iisc-aim/UVH-26", REPO_FILE, local_dir=tmp)
        shutil.move(path, TARGET)
        shutil.rmtree(tmp)
    print(TARGET, TARGET.stat().st_size, "bytes")
    print(YOLO(TARGET).names)


if __name__ == "__main__":
    main()
