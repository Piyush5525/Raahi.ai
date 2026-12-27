"""Part B stage 5: track and count every usable clip at 640, 960 and 1280.

    python ML/src/compare_sizes.py

Writes ML/results/size_comparison.csv/.md, a line-only copy of each clip for
counting by hand, and a BLANK ML/results/manual_count.csv (never overwritten).
"""
import csv

import cv2

import track
from count import frame_size, run_clip, usable_clips, write_counts
from evaluate import md_table
from vehicle_groups import GROUPS

RESULTS = track.ROOT / "results"
SIZES = [640, 960, 1280]


def write_line_only(path, config):
    """The original clip with just the counting line, so hand counts are not biased by model boxes."""
    capture = track.open_video(path)
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    size = frame_size(path)
    p1, p2 = [(int(x), int(y)) for x, y in track.line_pixels(config, *size)]
    writer = track.video_writer(RESULTS / "videos" / f"{path.stem}_line_only.mp4", fps, size)
    for frame in track.frames_of(path):
        cv2.line(frame, p1, p2, (0, 0, 255), 3, cv2.LINE_AA)
        writer.write(frame)
    writer.release()


def write_manual_sheet(clips):
    target = RESULTS / "manual_count.csv"
    if target.exists():
        print("Keeping existing ML/results/manual_count.csv")
        return
    with open(target, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["clip", "group", "direction", "manual_count"])
        for name, config in clips.items():
            for direction in config["direction"].values():
                writer.writerows([name, group, direction, ""] for group in GROUPS)


def main():
    clips = usable_clips()
    stats, crossings = {}, []
    for name, config in clips.items():
        path = track.ROOT / "data" / "clips" / name
        write_line_only(path, config)
        for size in SIZES:
            found, observations, run = run_clip(name, config, imgsz=size)
            crossings += found
            stats[name, size] = {**run, **track.track_stats(observations, track.video_info(path)[0])}
            print(name, size, {k: stats[name, size][k] for k in ("fps", "tracks", "short_tracks")})
    write_counts(RESULTS / "counts_sizes.csv", crossings)
    write_manual_sheet(clips)

    header = ["clip", "imgsz", "FPS", "tracks", "tracks < 0.5 s", "direction", *GROUPS, "total"]
    rows = []
    for (name, size), s in stats.items():
        for direction in clips[name]["direction"].values():
            counted = [c["group"] for c in crossings
                       if (c["clip"], c["imgsz"], c["direction"]) == (name, size, direction)]
            rows.append([name, size, f"{s['fps']:.1f}", s["tracks"], s["short_tracks"], direction,
                         *(counted.count(g) for g in GROUPS), len(counted)])
    with open(RESULTS / "size_comparison.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([header, *rows])
    text = "\n\n".join([
        "# Counts per clip and image size",
        md_table(header, rows),
        "FPS covers detection, group NMS and tracking, not reading or writing video. It varies between runs on a laptop GPU. "
        "These counts have NOT been checked against hand counts, so no accuracy is claimed.",
    ])
    (RESULTS / "size_comparison.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
