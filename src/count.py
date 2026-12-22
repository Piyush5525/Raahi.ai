"""Count tracked vehicles that cross each clip's counting line.

    python src/count.py

Reads results/tracks/*_960.csv (made by track.py) and config/clips.yaml.
Writes results/counts.csv, a preview of every line, and one numbered crop per
counted vehicle in results/crossings/<clip>/.
"""
import csv
import shutil

import cv2
import yaml

from tracking_logic import LineCounter, bottom_centre, smooth
from track import CLIPS_CONFIG, ROOT, frames_of, line_pixels, video_info

MARGIN = 0.01        # dead band around the line, fraction of frame height
SMOOTH_FRAMES = 5    # moving median of the bottom-centre point
MIN_SECONDS = 0.5    # shorter tracks are not reliable enough to count
MIN_TRAVEL = 0.02    # whole-track movement across the line, fraction of frame height
SIZES = [960]
PREVIEWS = ROOT / "results" / "clip_previews"
CROSSINGS = ROOT / "results" / "crossings"
COLUMNS = ["number", "clip", "imgsz", "time_s", "frame", "track_id", "group", "direction"]


def usable_clips():
    """{clip name: config} for every clip that is not rejected."""
    clips = yaml.safe_load(CLIPS_CONFIG.read_text(encoding="utf-8"))["clips"]
    return {name: c for name, c in clips.items() if c["verdict"] != "REJECT"}


def frame_size(path):
    return video_info(path)[1:]


def count_rows(rows, config, width, height, fps):
    """Crossings from track CSV rows, at most one per track.

    A crossing counts only if the track lasts MIN_SECONDS and, taken as a
    whole, started on one side of the line and ended on the other.
    """
    tracks = {}
    for row in rows:
        tracks.setdefault(int(row["track_id"]), []).append(row)
    counter = LineCounter(*line_pixels(config, width, height), MARGIN * height)
    crossings = []
    for track_id, seen in tracks.items():
        if len(seen) < MIN_SECONDS * fps:
            continue
        seen.sort(key=lambda r: int(r["frame"]))
        boxes = [[float(r[k]) for k in ("x1", "y1", "x2", "y2")] for r in seen]
        points = smooth([bottom_centre(b) for b in boxes], SMOOTH_FRAMES)
        overall = counter.crossed_side(points, MIN_TRAVEL * height)
        if overall is None:
            continue
        for row, box, point in zip(seen, boxes, points):
            if counter.update(track_id, point) == overall:
                crossings.append({"time_s": float(row["time_s"]), "frame": int(row["frame"]),
                                  "track_id": track_id, "group": row["group"], "box": box,
                                  "direction": counter.direction_name(overall, config["direction"])})
                break
    return sorted(crossings, key=lambda c: (c["frame"], c["track_id"]))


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
            x1, y1, x2, y2 = (int(v) for v in c["box"])
            cv2.line(image, p1, p2, (0, 0, 255), 3, cv2.LINE_AA)
            cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 255), 3)
            pad = max(150, (x2 - x1) // 2, (y2 - y1) // 2)
            crop = image[max(y1 - pad, 0):y2 + pad, max(x1 - pad, 0):x2 + pad]
            scale = 640 / max(crop.shape[:2])
            crop = cv2.resize(crop, None, fx=scale, fy=scale)
            label = f"#{c['number']} {c['group']} {c['direction']} t={c['time_s']:.1f}s"
            for colour, weight in (((0, 0, 0), 5), ((255, 255, 255), 1)):
                cv2.putText(crop, label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, weight, cv2.LINE_AA)
            name = f"{c['number']:03d}_{c['group']}_{c['direction'].replace(' ', '-')}.jpg"
            cv2.imwrite(str(folder / name), crop)


def draw_preview(name, config):
    """Save the line, with its direction labels, on the clip's preview frame."""
    stem = name.rsplit(".", 1)[0]
    image = cv2.imread(str(PREVIEWS / f"{stem}.jpg"))
    if image is None:
        raise ValueError(f"No preview for {name}: run src/check_clips.py first")
    height, width = image.shape[:2]
    p1, p2 = [(int(x), int(y)) for x, y in line_pixels(config, width, height)]
    cv2.line(image, p1, p2, (0, 0, 255), 4, cv2.LINE_AA)
    label = "counting line  |  " + "  ".join(f"{move}: {text}" for move, text in config["direction"].items())
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 6, cv2.LINE_AA)
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(PREVIEWS / f"{stem}_line.jpg"), image)


def count_all(sizes=SIZES, crops=True):
    """Count every usable clip that has a track CSV; save counts.csv and the crops."""
    results = []
    for name, config in usable_clips().items():
        draw_preview(name, config)
        video = ROOT / "data" / "clips" / name
        fps, width, height = video_info(video)
        stem = name.rsplit(".", 1)[0]
        for size in sizes:
            tracks = ROOT / "results" / "tracks" / f"{stem}_{size}.csv"
            if not tracks.exists():
                continue
            with open(tracks, newline="", encoding="utf-8") as f:
                crossings = count_rows(csv.DictReader(f), config, width, height, fps)
            for number, c in enumerate(crossings, 1):
                c.update(number=number, clip=name, imgsz=size)
            if crops and size == 960:
                save_crops(video, config, crossings, CROSSINGS / stem)
            results += crossings
    with open(ROOT / "results" / "counts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    return results


def main():
    totals = {}
    for c in count_all():
        key = (c["clip"], c["imgsz"], c["direction"], c["group"])
        totals[key] = totals.get(key, 0) + 1
    for key, n in sorted(totals.items()):
        print(*key, n, sep="  ")


if __name__ == "__main__":
    main()
