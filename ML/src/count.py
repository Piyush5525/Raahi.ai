"""Count vehicles crossing each clip's line. LIVE by default.

    python ML/src/count.py                    # live: current and past frames only
    python ML/src/count.py --model X          # larger model
    python ML/src/count.py --offline          # merge and rejoin tracks first (needs the whole clip)
    python ML/src/count.py --check-causal     # prove that cutting a video short changes nothing earlier

Live S at 960 writes ML/results/counts.csv and one crop per counted vehicle in
ML/results/crossings/<clip>/. Other runs write ML/results/counts_<name>.csv.
Line and direction for each clip come from ML/config/clips.yaml.
"""
import argparse
import csv
import itertools
import json
import shutil

import cv2
import torch
import yaml

from track import CLIPS_CONFIG, ROOT, apply_fixes, frames_of, line_pixels, track_stream, video_info
from tracking_logic import LiveCounter, live_crossings

MARGIN = 0.01  # dead zone on each side of the line, fraction of frame height
IMGSZ = 960
PREVIEWS = ROOT / "results" / "clip_previews"
CROSSINGS = ROOT / "results" / "crossings"
COLUMNS = ["number", "clip", "imgsz", "time_s", "frame", "track_id", "group", "direction"]


def usable_clips():
    """{clip name: config} for every clip that is not rejected."""
    clips = yaml.safe_load(CLIPS_CONFIG.read_text(encoding="utf-8"))["clips"]
    return {name: c for name, c in clips.items() if c["verdict"] != "REJECT"}


def frame_size(path):
    return video_info(path)[1:]


def weights_path(model):
    return ROOT / "models" / f"UVH-26-MV-YOLOv11-{model}.pt"


def make_counter(config, width, height):
    return LiveCounter(*line_pixels(config, width, height), MARGIN * height, config["direction"])


def run_clip(name, config, model="S", imgsz=IMGSZ, offline=False, max_frames=None):
    """Count one clip. Returns (crossings, observations, stats)."""
    video = ROOT / "data" / "clips" / name
    fps, width, height = video_info(video)
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
    stats, observations = {}, []
    per_frame = track_stream(itertools.islice(frames_of(video), max_frames), imgsz, weights_path(model),
                             stats=stats)
    if offline:  # needs every frame before anything can be counted
        fixed = apply_fixes([o for frame in per_frame for o in frame], fps)[0]
        per_frame = [list(g) for _, g in itertools.groupby(fixed, key=lambda o: o["frame"])]

    def keep(source):
        for frame in source:
            observations.extend(frame)
            yield frame

    crossings = []
    for number, c in enumerate(live_crossings(keep(per_frame), make_counter(config, width, height)), 1):
        crossings.append({**c, "number": number, "clip": name, "imgsz": imgsz,
                          "time_s": round(c["frame"] / fps, 3)})
    summary = {"fps": stats["frames"] / stats["seconds"], "frames": stats["frames"]}
    if torch.cuda.is_available():
        summary["vram_allocated_mib"] = round(torch.cuda.max_memory_allocated() / 2**20)
        summary["vram_reserved_mib"] = round(torch.cuda.max_memory_reserved() / 2**20)
    return crossings, observations, summary


def crop_box(image, box, label, colour=(0, 255, 255)):
    """640 px picture of the area around a box, with the box and a label."""
    x1, y1, x2, y2 = (int(v) for v in box)
    image = image.copy()
    cv2.rectangle(image, (x1, y1), (x2, y2), colour, 3)
    pad = max(150, (x2 - x1) // 2, (y2 - y1) // 2)
    crop = image[max(y1 - pad, 0):y2 + pad, max(x1 - pad, 0):x2 + pad]
    scale = 640 / max(crop.shape[:2])
    crop = cv2.resize(crop, None, fx=scale, fy=scale)
    for ink, weight in (((0, 0, 0), 5), ((255, 255, 255), 1)):
        cv2.putText(crop, label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, ink, weight, cv2.LINE_AA)
    return crop


def save_crops(video, config, crossings, folder):
    """One numbered picture per crossing: the vehicle, the line and what was recorded."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    wanted = {}
    for c in crossings:
        wanted.setdefault(c["frame"], []).append(c)
    if not wanted:
        return
    _, width, height = video_info(video)
    p1, p2 = [(int(x), int(y)) for x, y in line_pixels(config, width, height)]
    for index, frame in enumerate(frames_of(video)):
        for c in wanted.get(index, []):
            image = frame.copy()
            cv2.line(image, p1, p2, (0, 0, 255), 3, cv2.LINE_AA)
            label = f"#{c['number']} {c['group']} {c['direction']} t={c['time_s']:.1f}s"
            name = f"{c['number']:03d}_{c['group']}_{c['direction'].replace(' ', '-')}.jpg"
            cv2.imwrite(str(folder / name), crop_box(image, c["box"], label))


def draw_preview(name, config):
    """Save the line, with its direction labels, on the clip's preview frame."""
    stem = name.rsplit(".", 1)[0]
    image = cv2.imread(str(PREVIEWS / f"{stem}.jpg"))
    if image is None:
        raise ValueError(f"No preview for {name}: run ML/src/check_clips.py first")
    height, width = image.shape[:2]
    p1, p2 = [(int(x), int(y)) for x, y in line_pixels(config, width, height)]
    cv2.line(image, p1, p2, (0, 0, 255), 4, cv2.LINE_AA)
    label = "counting line  |  " + "  ".join(f"{move}: {text}" for move, text in config["direction"].items())
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 6, cv2.LINE_AA)
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(PREVIEWS / f"{stem}_line.jpg"), image)


def write_counts(path, crossings):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(crossings)


def check_causal(name, config, model, imgsz):
    """The first half of a video alone must give exactly the crossings the full video gives there."""
    full, _, stats = run_clip(name, config, model, imgsz)
    half = stats["frames"] // 2
    cut = run_clip(name, config, model, imgsz, max_frames=half)[0]

    def key(c):
        return c["frame"], c["track_id"], c["group"], c["direction"]

    same = [key(c) for c in cut] == [key(c) for c in full if c["frame"] < half]
    print(f"{name}: first {half} frames alone give {len(cut)} crossings; identical to full run: {same}")
    return same


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", choices=["S", "X"], default="S")
    parser.add_argument("--imgsz", type=int, default=IMGSZ)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--clips", nargs="*", help="only clips whose name starts with one of these")
    parser.add_argument("--check-causal", action="store_true")
    args = parser.parse_args()

    clips = {n: c for n, c in usable_clips().items()
             if not args.clips or n.startswith(tuple(args.clips))}
    if args.check_causal:
        results = [check_causal(n, c, args.model, args.imgsz) for n, c in clips.items()]
        raise SystemExit(0 if all(results) else 1)

    default = args.model == "S" and args.imgsz == IMGSZ and not args.offline and not args.clips
    suffix = f"{args.model}_{args.imgsz}" + ("_offline" if args.offline else "") + ("_partial" if args.clips else "")
    everything, runs = [], {}
    for name, config in clips.items():
        crossings, _, stats = run_clip(name, config, args.model, args.imgsz, args.offline)
        everything += crossings
        runs[name] = stats
        print(name, f"counted {len(crossings)}", {k: round(v, 1) for k, v in stats.items()})
        if default:
            draw_preview(name, config)
            save_crops(ROOT / "data" / "clips" / name, config, crossings, CROSSINGS / name.rsplit(".", 1)[0])
    write_counts(ROOT / "results" / ("counts.csv" if default else f"counts_{suffix}.csv"), everything)
    with open(ROOT / "results" / f"run_{suffix}.json", "w", encoding="utf-8") as f:
        json.dump(runs, f, indent=2)


if __name__ == "__main__":
    main()
