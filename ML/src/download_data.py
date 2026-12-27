"""Stage 3: download the MV validation labels and a small, fixed set of images.

Never downloads the whole dataset (~90 GB): every file is requested by name.
"""
import json
import random
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"
IMAGES = SAMPLES / "images"
CACHE = ROOT / "data" / "uvh26"
REPO = "iisc-aim/UVH-26"
ANN_FILE = "UVH-26-Val/UVH-26-MV-Val.json"
N_IMAGES = 100
SEED = 42


def pick(paths, n, seed):
    """Pick n paths, split as evenly as possible across their subfolders."""
    folders = {}
    for p in sorted(paths):
        folders.setdefault(str(PurePosixPath(p).parent), []).append(p)
    rng = random.Random(seed)
    names = sorted(folders)
    chosen = []
    for i, name in enumerate(names):
        share = n // len(names) + (1 if i < n % len(names) else 0)
        chosen += rng.sample(folders[name], share)
    return sorted(chosen)


def fetch(repo_path):
    return Path(hf_hub_download(REPO, repo_path, repo_type="dataset", local_dir=CACHE))


def main():
    IMAGES.mkdir(parents=True, exist_ok=True)
    ann_path = SAMPLES / PurePosixPath(ANN_FILE).name
    if not ann_path.exists():
        shutil.move(fetch(ANN_FILE), ann_path)
    labelled = {im["file_name"] for im in json.loads(ann_path.read_text(encoding="utf-8"))["images"]}

    files = HfApi().list_repo_files(REPO, repo_type="dataset")
    val = [f for f in files
           if f.startswith("UVH-26-Val/") and f.endswith(".png") and PurePosixPath(f).name in labelled]
    chosen = pick(val, N_IMAGES, SEED)
    listing = "\n".join(chosen) + "\n"
    (SAMPLES / "test_images.txt").write_text(listing)
    (ROOT / "results" / "test_images.txt").write_text(listing)

    def get_image(repo_path):
        dest = IMAGES / PurePosixPath(repo_path).name
        if not dest.exists():
            shutil.move(fetch(repo_path), dest)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(get_image, chosen))
    shutil.rmtree(CACHE, ignore_errors=True)
    print(f"{len(val)} labelled val images in repo; downloaded {len(list(IMAGES.glob('*.png')))} (seed {SEED})")


if __name__ == "__main__":
    main()
