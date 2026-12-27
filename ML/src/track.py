"""Part B stage 3: detect and track vehicles in a video with ByteTrack.

    python ML/src/track.py ML/data/clips/clip.mp4 --imgsz 960

Writes ML/results/tracks/<clip>_<imgsz>.csv and ML/results/videos/<clip>_<imgsz>.mp4.
A vehicle's group is the majority vote over the frames seen so far (--offline:
over the whole track, after merging and rejoining tracks).
"""
import argparse
import csv
import time
from pathlib import Path

import cv2
import torch
import yaml
from ultralytics import YOLO

from detect import COLORS, NMS_IOU, ROOT, WEIGHTS
from group_nms import dedupe_result
from track_fixes import group_tracks, merge_cross_group, rejoin
from tracking_logic import bottom_centre, majority_group
from vehicle_groups import group_of

TRACKER = ROOT / "config" / "bytetrack.yaml"
CLIPS_CONFIG = ROOT / "config" / "clips.yaml"
TRACK_CONF = 0.1  # ByteTrack uses the low-confidence boxes in its second matching step
TRAIL_FRAMES = 30
WARMUP = 5
CSV_COLUMNS = ["frame", "time_s", "track_id", "group", "confidence", "x1", "y1", "x2", "y2"]


def clip_config(name):
    if not CLIPS_CONFIG.exists():
        return None
    return yaml.safe_load(CLIPS_CONFIG.read_text(encoding="utf-8"))["clips"].get(name)


def line_pixels(config, width, height):
    """The configured line (fractions of the frame) in pixels."""
    return [(x * width, y * height) for x, y in config["line"]]


def apply_group_nms(predictor):
    predictor.results = [dedupe_result(r) for r in predictor.results]


def open_video(path):
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"Cannot open video: {path}")
    return capture


def frames_of(path):
    capture = open_video(path)
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        yield frame
    capture.release()


def video_writer(path, fps, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    if not writer.isOpened():
        raise ValueError(f"Cannot write video: {path}")
    return writer


def track_stream(frames, imgsz, weights=WEIGHTS, tracker=TRACKER, stats=None):
    """Yield the observations of one frame at a time; frames are read only as needed.

    Detection, group NMS and ByteTrack. Each observation carries this frame's
    group. stats, if given, receives the frame count and processing time.
    """
    model = YOLO(weights)  # a new model per video, so the tracker and its IDs start fresh
    # Registered before the first track() call, so it runs before the tracker's own callback.
    model.add_callback("on_predict_postprocess_end", apply_group_nms)
    device = 0 if torch.cuda.is_available() else "cpu"
    stats = {} if stats is None else stats
    stats.update(frames=0, seconds=0.0)

    def step(frame):
        return model.track(frame, persist=True, tracker=str(tracker), conf=TRACK_CONF, iou=NMS_IOU,
                           imgsz=imgsz, device=device, quantize=16 if device == 0 else None, verbose=False)[0]

    for index, frame in enumerate(frames):
        if index == 0:
            for _ in range(WARMUP):
                step(frame)
            model.predictor.trackers[0].reset()
        start = time.perf_counter()
        boxes = step(frame).boxes.cpu()
        if device == 0:
            torch.cuda.synchronize()
        stats["seconds"] += time.perf_counter() - start  # detection + NMS + tracking, no video read/write
        stats["frames"] += 1
        observations = []
        if boxes.id is not None:
            for track_id, cls, conf, box in zip(boxes.id.int().tolist(), boxes.cls.int().tolist(),
                                                boxes.conf.tolist(), boxes.xyxy.tolist()):
                observations.append({"frame": index, "track_id": track_id,
                                     "group": group_of(model.names[cls]), "conf": conf, "box": box})
        yield observations


def track_frames(path, imgsz, tracker=TRACKER, weights=WEIGHTS):
    """Run a whole video. Returns (observations, frame count, processing FPS)."""
    stats = {}
    observations = [o for frame in track_stream(frames_of(path), imgsz, weights, tracker, stats) for o in frame]
    return observations, stats["frames"], stats["frames"] / stats["seconds"]


def groups_so_far(observations):
    """Copy of the observations with each group = the majority up to that frame."""
    seen, out = {}, []
    for o in observations:  # in frame order
        history = seen.setdefault(o["track_id"], [])
        history.append((o["group"], o["conf"]))
        out.append({**o, "group": majority_group(history)})
    return out


def vote_groups(observations):
    """Replace each frame's group with the majority group of its track."""
    per_track = {}
    for o in observations:
        per_track.setdefault(o["track_id"], []).append((o["group"], o["conf"]))
    groups = {track_id: majority_group(seen) for track_id, seen in per_track.items()}
    for o in observations:
        o["group"] = groups[o["track_id"]]
    return observations


def write_annotated(path, observations, target, line=None):
    capture = open_video(path)
    fps = capture.get(cv2.CAP_PROP_FPS)
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    capture.release()
    by_frame = {}
    for o in observations:
        by_frame.setdefault(o["frame"], []).append(o)
    writer, trails = video_writer(target, fps, size), {}
    for index, frame in enumerate(frames_of(path)):
        if line:
            cv2.line(frame, *[(int(x), int(y)) for x, y in line], (255, 255, 255), 3, cv2.LINE_AA)
        for o in by_frame.get(index, []):
            color = COLORS[o["group"]]
            x1, y1, x2, y2 = (int(round(v)) for v in o["box"])
            trail = trails.setdefault(o["track_id"], [])
            trail.append((index, tuple(int(v) for v in bottom_centre(o["box"]))))
            points = [p for f, p in trail if index - f < TRAIL_FRAMES]
            for a, b in zip(points, points[1:]):
                cv2.line(frame, a, b, color, 2, cv2.LINE_AA)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"{o['group']} #{o['track_id']}", (x1, max(y1 - 5, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)
        writer.write(frame)
    writer.release()


def video_info(path):
    capture = open_video(path)
    fps = capture.get(cv2.CAP_PROP_FPS)
    width, height = (int(capture.get(k)) for k in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    return fps, width, height


def track_stats(observations, fps):
    """Number of tracks and how many span less than 0.5 s."""
    spans = [(min(t), max(t)) for t in group_tracks(observations).values()]
    return {"tracks": len(spans), "short_tracks": sum((b - a + 1) / fps < 0.5 for a, b in spans)}


def apply_fixes(observations, fps):
    """Vote a group per track, merge double tracks, then rejoin broken ones."""
    vote_groups(observations)
    observations, merges = merge_cross_group(observations)
    observations, joins = rejoin(observations, fps)
    return observations, merges, joins


def write_outputs(path, imgsz, observations):
    """Track CSV and annotated video for one clip."""
    fps, width, height = video_info(path)
    csv_path = ROOT / "results" / "tracks" / f"{path.stem}_{imgsz}.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_COLUMNS)
        for o in observations:
            writer.writerow([o["frame"], round(o["frame"] / fps, 3), o["track_id"], o["group"],
                             round(o["conf"], 4), *(round(v, 1) for v in o["box"])])

    config = clip_config(path.name)
    line = line_pixels(config, width, height) if config and "line" in config else None
    video_path = ROOT / "results" / "videos" / f"{path.stem}_{imgsz}.mp4"
    write_annotated(path, observations, video_path, line)
    return csv_path, video_path


def run(path, imgsz, offline=False):
    """Track one clip, write its CSV and video, and return summary numbers.

    Live by default: groups use past frames only. offline=True also merges and
    rejoins tracks and votes each group over the whole track.
    """
    path = Path(path)
    fps = video_info(path)[0]
    observations, frames, speed = track_frames(path, imgsz)
    merges, joins = [], []
    if offline:
        observations, merges, joins = apply_fixes(observations, fps)
    else:
        observations = groups_so_far(observations)
    csv_path, video_path = write_outputs(path, imgsz, observations)
    return {"frames": frames, "fps": speed, **track_stats(observations, fps),
            "merged": len(merges), "rejoined": len(joins), "csv": csv_path, "video": video_path}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video", type=Path)
    parser.add_argument("--imgsz", type=int, default=960)
    parser.add_argument("--offline", action="store_true", help="merge and rejoin tracks afterwards")
    args = parser.parse_args()
    for key, value in run(args.video, args.imgsz, args.offline).items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
