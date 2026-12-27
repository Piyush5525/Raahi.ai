"""System 3: frozen DINOv2 features for the whole frame and a grid of tiles, 8 frames a second.

    python ML/src/collision_features.py       # pilot + validation clips and my clips A, B, C; resumable

Each clip is saved to ML/data/collision/features/<name>.npz as soon as it is done. Test clips are never read.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pandas as pd
import torch
from transformers import AutoModel

from collision_data import CFG, DATA, ROOT, WORK

FEATURES = WORK / "features"
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


def tile_boxes(tiles, frac):
    """(x1, y1, x2, y2) of each tile as fractions of the frame, row by row."""
    starts = [i * (1 - frac) / (tiles - 1) for i in range(tiles)]
    return [(x, y, x + frac, y + frac) for y in starts for x in starts]


def crops_of(frame):
    h, w = frame.shape[:2]
    size = (CFG["size"], CFG["size"])
    parts = [frame] + [frame[int(y1 * h):round(y2 * h), int(x1 * w):round(x2 * w)]
                       for x1, y1, x2, y2 in tile_boxes(CFG["tiles"], CFG["tile_frac"])]
    return np.stack([cv2.resize(p, size, interpolation=cv2.INTER_AREA)[:, :, ::-1] for p in parts])


def read_clip(path, end_s=None):
    """Crops at sample_fps (up to end_s), plus the grey frame difference between samples."""
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    crops, motion, previous, frame, index, k = [], [], None, None, -1, 0
    while True:
        second = k / CFG["sample_fps"]
        if end_s is not None and second > end_s:
            break
        wanted = round(second * fps)
        while index < wanted:
            if not capture.grab():
                capture.release()
                return np.stack(crops), np.array(motion, np.float32)
            index += 1
            frame = None
        if frame is None:  # the same frame is reused when the video is slower than sample_fps
            ok, frame = capture.retrieve()
            if not ok:
                break
        grey = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA)
        motion.append(0.0 if previous is None else float(cv2.absdiff(grey, previous).mean()))
        previous = grey
        crops.append(crops_of(frame))
        k += 1
    capture.release()
    return np.stack(crops), np.array(motion, np.float32)


@torch.inference_mode()
def encode(model, crops, device, batch=160):
    """(frames, crops, 2 x hidden): the class token and the mean patch token."""
    flat = torch.from_numpy(crops.reshape(-1, *crops.shape[2:]).copy()).permute(0, 3, 1, 2)
    out = []
    for i in range(0, len(flat), batch):
        x = (flat[i:i + batch].float() / 255 - MEAN) / STD
        with torch.autocast("cuda", dtype=torch.float16):
            tokens = model(pixel_values=x.to(device, non_blocking=True)).last_hidden_state
        out.append(torch.cat([tokens[:, 0], tokens[:, 1:].mean(1)], 1).half().cpu())
    return torch.cat(out).numpy().reshape(*crops.shape[:2], -1)


def jobs():
    """(name, video path, seconds needed) for every clip the pilot reads."""
    meta = pd.read_csv(WORK / "splits.csv")
    meta = meta[meta.excluded.isna() & (meta.pilot | (meta.split == "val"))]
    reach = CFG["after_s"] + CFG["window_s"]  # later aftermath is never used
    out = [(r.path.split("/")[-1][:-4], DATA / r.path, r.accident_time + reach) for r in meta.itertuples()]
    return out + [(p.stem, p, None) for p in sorted((ROOT / "data" / "clips").glob("*.mp4"))]


def main():
    FEATURES.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs() if not (FEATURES / f"{j[0]}.npz").exists()]
    print(f"{len(todo)} clips to encode", flush=True)
    device = "cuda"
    model = AutoModel.from_pretrained(CFG["backbone"]).eval().to(device)
    torch.cuda.reset_peak_memory_stats()
    start, frames = time.time(), 0
    with ThreadPoolExecutor(4) as pool:
        for block in range(0, len(todo), 8):  # decode a few ahead, not the whole set
            part = todo[block:block + 8]
            for (name, _, _), (crops, motion) in zip(part, pool.map(lambda j: read_clip(j[1], j[2]), part)):
                features = encode(model, crops, device)
                temporary = FEATURES / f"{name}.tmp.npz"
                np.savez(temporary, features=features, motion=motion)
                temporary.replace(FEATURES / f"{name}.npz")
                frames += len(motion)
            print(f"{min(block + 8, len(todo))}/{len(todo)} clips, {time.time() - start:.0f} s", flush=True)
    log = WORK / "extract_log.json"
    old = json.loads(log.read_text()) if log.exists() else {"seconds": 0, "frames": 0, "peak_vram_mib": 0}
    peak = torch.cuda.max_memory_reserved() / 2**20
    log.write_text(json.dumps({"seconds": old["seconds"] + time.time() - start, "frames": old["frames"] + frames,
                               "peak_vram_mib": max(old["peak_vram_mib"], peak)}))
    print(f"done: {frames} frames, peak GPU memory reserved {peak:.0f} MiB")


if __name__ == "__main__":
    main()
