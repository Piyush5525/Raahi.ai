"""Part B stage 4: count tracked vehicles that cross each clip's counting line.

    python src/count.py

Reads results/tracks/*.csv (made by track.py) and config/clips.yaml.
Writes results/counts.csv and a preview of every line.
"""
import csv

import cv2
import yaml

from tracking_logic import LineCounter, bottom_centre
from track import CLIPS_CONFIG, ROOT, line_pixels, open_video

MARGIN = 0.01  # dead band around the line, as a fraction of frame height
SIZES = [640, 960, 1280]
PREVIEWS = ROOT / "results" / "clip_previews"


def usable_clips():
    """{clip name: config} for every clip that is not rejected."""
    clips = yaml.safe_load(CLIPS_CONFIG.read_text(encoding="utf-8"))["clips"]
    return {name: c for name, c in clips.items() if c["verdict"] != "REJECT"}


def frame_size(path):
    capture = open_video(path)
    size = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    return size


def count_rows(rows, config, width, height):
    """Crossings from track CSV rows (in frame order), one per track at most."""
    counter = LineCounter(*line_pixels(config, width, height), MARGIN * height)
    crossings = []
    for row in rows:
        box = [float(row[k]) for k in ("x1", "y1", "x2", "y2")]
        side = counter.update(row["track_id"], bottom_centre(box))
        if side is not None:
            crossings.append({"time_s": float(row["time_s"]), "track_id": int(row["track_id"]),
                              "group": row["group"],
                              "direction": counter.direction_name(side, config["direction"])})
    return crossings


def draw_preview(name, config):
    """Save the line, with its direction labels, on the clip's preview frame."""
    stem = name.rsplit(".", 1)[0]
    image = cv2.imread(str(PREVIEWS / f"{stem}.jpg"))
    if image is None:
        raise ValueError(f"No preview for {name}: run src/check_clips.py first")
    height, width = image.shape[:2]
    p1, p2 = [(int(x), int(y)) for x, y in line_pixels(config, width, height)]
    cv2.line(image, p1, p2, (0, 0, 255), 4, cv2.LINE_AA)
    label = f"counting line  |  down: {config['direction']['down']}  up: {config['direction']['up']}"
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 6, cv2.LINE_AA)
    cv2.putText(image, label, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(PREVIEWS / f"{stem}_line.jpg"), image)


def count_all(sizes=SIZES):
    """Count every usable clip at every size that has a track CSV, and save counts.csv."""
    results = []
    for name, config in usable_clips().items():
        draw_preview(name, config)
        width, height = frame_size(ROOT / "data" / "clips" / name)
        for size in sizes:
            tracks = ROOT / "results" / "tracks" / f"{name.rsplit('.', 1)[0]}_{size}.csv"
            if not tracks.exists():
                continue
            with open(tracks, newline="", encoding="utf-8") as f:
                crossings = count_rows(csv.DictReader(f), config, width, height)
            results += [{"clip": name, "imgsz": size, **c} for c in crossings]
    with open(ROOT / "results" / "counts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["clip", "imgsz", "time_s", "track_id", "group", "direction"])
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
