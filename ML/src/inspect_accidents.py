"""System 3 preparation: look at the ACCIDENT dataset. Nothing here detects collisions.

    python ML/src/inspect_accidents.py          # charts, pick and fetch 12 clips, previews, live System 1

Needs ML/data/accident/metadata-real.csv (fetched with kagglehub from picekl/accident,
licence CC BY-NC-SA 4.0). Only 12 videos are downloaded, never the full dataset.
"""
import pickle

import cv2
import kagglehub
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from ultralytics import YOLO

from count import IMGSZ, weights_path
from detect import CONF, NMS_IOU
from group_nms import keep_indices
from kagglehub.clients import build_kaggle_client
from kagglesdk.datasets.types.dataset_api_service import ApiListDatasetFilesRequest
from matching import iou
from track import ROOT, frames_of, track_stream, video_info

DATA = ROOT / "data" / "accident"
PREVIEWS = ROOT / "results" / "accident_previews"
CHARTS = ROOT / "results" / "accident_charts"
SEED = 42
PER_TYPE = {"single": 3, "t-bone": 3, "rear-end": 2, "sideswipe": 2, "head-on": 2}
MAX_BYTES = 2e9


def charts(meta):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(meta.accident_time, bins=range(0, 94, 2), color="#4c72b0")
    ax.set(xlabel="accident time (seconds from clip start)", ylabel="clips",
           title=f"When the accident happens ({len(meta)} real clips)")
    fig.tight_layout()
    fig.savefig(CHARTS / "accident_times.png", dpi=120)
    counts = meta.type.value_counts()
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar_label(ax.bar(counts.index, counts.values, color="#4c72b0"))
    ax.set(ylabel="clips", title=f"Collision types ({len(meta)} real clips)")
    fig.tight_layout()
    fig.savefig(CHARTS / "collision_types.png", dpi=120)
    plt.close("all")


def listed_sizes():
    sizes, token = {}, None
    with build_kaggle_client() as client:
        while True:
            request = ApiListDatasetFilesRequest()
            request.owner_slug, request.dataset_slug, request.page_size = "picekl", "accident", 1000
            if token:
                request.page_token = token
            response = client.datasets.dataset_api_client.list_dataset_files(request)
            sizes.update({f.name: f.total_bytes for f in response.files})
            token = response.next_page_token
            if not token:
                return sizes


def pick(meta):
    parts = [meta[meta.type == kind].sample(n, random_state=SEED) for kind, n in PER_TYPE.items()]
    return pd.concat(parts).reset_index(drop=True)


def raw_detections(video):
    """Detector boxes after group NMS, summed over all frames."""
    model, total = YOLO(weights_path("S")), 0
    for frame in frames_of(video):
        boxes = model.predict(frame, imgsz=IMGSZ, conf=CONF, iou=NMS_IOU, quantize=16, verbose=False)[0].boxes.cpu()
        names = [model.names[int(c)] for c in boxes.cls]
        total += len(keep_indices(boxes.xyxy, boxes.conf, names, NMS_IOU))
    return total


def study(row):
    video = DATA / row.path
    fps, width, height = video_info(video)
    frames = list(track_stream(frames_of(video), IMGSZ, weights_path("S")))
    n = len(frames)
    duration = n / fps
    tracks = {}
    for index, observations in enumerate(frames):
        for o in observations:
            tracks.setdefault(o["track_id"], {})[index] = o
    t = row.accident_time
    region = [row.x1 * width, row.y1 * height, row.x2 * width, row.y2 * height]
    centre = (row.center_x * width, row.center_y * height)
    at = lambda s: min(max(round(s * fps), 0), n - 1)

    def near(box):
        return (box[0] <= centre[0] <= box[2] and box[1] <= centre[1] <= box[3]) or iou(box, region) > 0.1

    involved = {tid for tid, seen in tracks.items()
                if any(at(t - 0.5) <= f <= at(t + 0.5) and near(o["box"]) for f, o in seen.items())}
    before = {tid for tid in involved if min(tracks[tid]) <= at(t - 1)}
    after = {tid for tid in before if max(tracks[tid]) >= at(t + 2)}
    result = {
        "path": row.path, "type": row.type, "fps": round(fps, 2), "resolution": f"{width}x{height}",
        "frames": n, "duration_s": round(duration, 1), "label_duration_s": round(row.duration, 1),
        "accident_s": row.accident_time, "label_frame_s": round(row.accident_frame / fps, 2),
        "before_s": round(t, 1), "after_s": round(duration - t, 1),
        "detections": raw_detections(video), "tracks": len(tracks),
        "short_tracks": sum((max(s) - min(s) + 1) / fps < 0.5 for s in tracks.values()),
        "at_accident": len(involved), "tracked_1s_before": len(before),
        "same_id_2s_after": len(after) if t + 2 <= duration else None,
    }
    return result, {"tracks": tracks, "involved": involved, "region": region, "fps": fps}


def preview(row, result):
    """One frame 2 s before the accident; the earlier of the two time labels is used."""
    second = min(row.accident_time, result["label_frame_s"]) - 2
    if second < 0:
        return None
    capture = cv2.VideoCapture(str(DATA / row.path))
    capture.set(cv2.CAP_PROP_POS_FRAMES, int(second * result["fps"]))
    ok, frame = capture.read()
    capture.release()
    if not ok:
        return None
    name = f"{row.type}_{row.path.split('/')[-1][:-4]}_t{second:.1f}s.jpg"
    cv2.imwrite(str(PREVIEWS / name), frame)
    return name


def main():
    meta = pd.read_csv(DATA / "metadata-real.csv")
    charts(meta)
    chosen = pick(meta)
    sizes = listed_sizes()
    total = sum(sizes[p] for p in chosen.path)
    print(f"12 chosen videos: {total / 1e6:.1f} MB")
    if total > MAX_BYTES:
        raise SystemExit("over the 2 GB limit; nothing downloaded")
    for path in chosen.path:
        if not (DATA / path).exists():
            kagglehub.dataset_download("picekl/accident", path=path, output_dir=str(DATA))
            if not (DATA / path).exists():  # single files must land where expected
                raise SystemExit(f"download did not produce {DATA / path}")
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    results, details = [], {}
    for row in chosen.itertuples():
        result, details[row.path] = study(row)
        result["preview"] = preview(row, result)
        results.append(result)
        print(result)
    pd.DataFrame(results).to_csv(DATA / "sample12.csv", index=False)
    with open(DATA / "sample12_tracks.pkl", "wb") as f:
        pickle.dump(details, f)


if __name__ == "__main__":
    main()
