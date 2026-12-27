"""System 2 stage 5: road access on the real clips, live.

    python ML/src/access_run.py                    # normal thresholds
    python ML/src/access_run.py --demo             # short window, clearly labelled, not a valid decision
    python ML/src/access_run.py --signal green     # only if the signal is KNOWN to be green

Writes ML/results/access/<clip>_<profile>.mp4 and timeline_<profile>.csv.
Uses live System 1 (YOLOv11-S, imgsz 960). Only vehicles are seen: debris,
barricades, water and fallen trees are NOT detected.
"""
import argparse
import csv
import json

import cv2
import numpy as np

from access_monitor import ZONES, Monitor, load
from count import IMGSZ, usable_clips, weights_path
from track import ROOT, frames_of, track_stream, video_info, video_writer
from tracking_logic import majority_group

OUT = ROOT / "results" / "access"
COLOURS = {"open": (0, 170, 0), "partial": (0, 165, 255), "suspected_closed": (0, 0, 220),
           "uncertain": (130, 130, 130)}


def text(image, line, x, y, colour=(255, 255, 255), size=0.9):
    cv2.putText(image, line, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, (0, 0, 0), 6, cv2.LINE_AA)
    cv2.putText(image, line, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, colour, 2, cv2.LINE_AA)


def draw_zones(image, clip_zones):
    height, width = image.shape[:2]

    def pixels(points):
        return np.array([(x * width, y * height) for x, y in points], np.int32)

    for direction in clip_zones.get("directions", {}).values():
        overlay = image.copy()
        for i, polygon in enumerate(direction["zones"].values()):
            cv2.fillPoly(overlay, [pixels(polygon)], [(255, 180, 0), (0, 220, 220), (220, 0, 220), (0, 200, 0)][i])
        cv2.addWeighted(overlay, 0.18, image, 0.82, 0, image)
        for name, polygon in direction["zones"].items():
            points = pixels(polygon)
            cv2.polylines(image, [points], True, (255, 255, 255), 2)
            x, y = points.mean(axis=0).astype(int)
            text(image, name, x - 40, y)
        for kind, colour in (("entry", (0, 255, 0)), ("exit", (0, 0, 255))):
            a, b = pixels(direction[f"{kind}_line"])
            cv2.line(image, a, b, colour, 4)
            text(image, kind, int(a[0]), int(a[1]) - 8, colour, 0.8)


def previews(zones):
    folder = ROOT / "results" / "zone_previews"
    folder.mkdir(parents=True, exist_ok=True)
    for name, clip in zones.items():
        stem = name.rsplit(".", 1)[0]
        image = cv2.imread(str(ROOT / "results" / "clip_previews" / f"{stem}.jpg"))
        draw_zones(image, clip)
        text(image, f"view: {clip['view']}" + ("  - NO ZONES, not assessed" if clip["view"] == "none" else ""), 30, 50)
        cv2.imwrite(str(folder / f"{stem}.jpg"), image)


def run_clip(name, clip_zones, profile, signal):
    video = ROOT / "data" / "clips" / name
    fps, width, height = video_info(video)
    monitor = Monitor(clip_zones, width, height, profile)
    stem = name.rsplit(".", 1)[0]
    writer = video_writer(OUT / f"{stem}_{profile}.mp4", fps, (width, height))
    current_frame = {}

    def feed():
        for frame in frames_of(video):
            current_frame["image"] = frame
            yield frame

    history, rows, results = {}, [], None
    # track_stream handles one frame before the next is read, so this stays live.
    for index, observations in enumerate(track_stream(feed(), IMGSZ, weights_path("S"))):
        for o in observations:
            seen = history.setdefault(o["track_id"], [])
            seen.append((o["group"], o["conf"]))
            o["group"] = majority_group(seen)  # majority so far
        t, frame = index / fps, current_frame["image"]
        new = monitor.update(t, frame, observations, signal)
        if new:
            results = new
            for direction, r in results.items():
                zones = r["evidence"]["zones"]
                rows.append({"clip": name, "profile": profile, "direction": direction, "time_s": round(t, 1),
                             "status": r["status"], "ambulance_access": r["ambulance_access"], "signal": signal,
                             "raw_status": r["raw_status"], "reason": r["reason"],
                             "unusual_stop": " ".join(r["unusual_stop"]),
                             "arrivals": sum(z["arrivals"] for z in zones.values()),
                             "car_or_larger_exits": sum(n for z in zones.values() for g, n in z["exits"].items()
                                                        if g in ("car", "bus", "truck", "van")),
                             "other_exits": sum(n for z in zones.values() for g, n in z["exits"].items()
                                                if g not in ("car", "bus", "truck", "van")),
                             "stopped": sum(z["stopped"] for z in zones.values()),
                             "evidence": json.dumps(r["evidence"], separators=(",", ":"))})
        image = frame.copy()
        draw_zones(image, clip_zones)
        for o in observations:
            x1, y1, x2, y2 = (int(v) for v in o["box"])
            cv2.rectangle(image, (x1, y1), (x2, y2), (255, 255, 255), 1)
        if profile == "demo":
            text(image, "DEMO WINDOW - not a valid road decision", 20, height - 60, (0, 255, 255), 1.1)
        text(image, "Vehicles only: debris, barricades, water, trees NOT detected", 20, height - 20, size=0.8)
        for i, (direction, r) in enumerate((results or {}).items()):
            y = 45 + 90 * i
            text(image, f"{direction}: {r['status'].upper()}  ambulance: {r['ambulance_access']}  "
                 f"signal: {signal}  t={t:.1f}s", 20, y, COLOURS[r["status"]], 1.1)
            text(image, r["reason"][:110], 20, y + 38, size=0.8)
            if r["unusual_stop"]:
                text(image, f"UNUSUAL STOP in {', '.join(r['unusual_stop'])} - operator check", 20, y + 72,
                     (0, 255, 255), 0.9)
        writer.write(image)
    writer.release()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--signal", choices=["unknown", "green", "red"], default="unknown")
    args = parser.parse_args()
    profile = "demo" if args.demo else "normal"
    zones = load(ZONES)["clips"]
    previews(zones)
    rows = []
    for name in usable_clips():
        if zones[name]["view"] == "none":
            print(f"SKIPPED {name}: no zones ({zones[name]['reason'].strip()})")
            continue
        found = run_clip(name, zones[name], profile, args.signal)
        rows += found
        statuses = [f"{r['time_s']:.0f}:{r['status']}" for r in found]
        print(name, profile, " ".join(statuses))
    suffix = "" if args.signal == "unknown" else f"_{args.signal}"
    with open(OUT / f"timeline_{profile}{suffix}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
