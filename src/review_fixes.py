"""Part B review: apply each fix one step at a time at imgsz 960 and record what changes.

    python src/review_fixes.py

Writes results/review_960.md/.csv, the final track CSVs, videos, counts,
crossing crops, lost-crossing crops and 5 rejoin examples.
"""
import csv
import random
import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np

import count
import track
from compare_sizes import write_line_only
from evaluate import md_table
from matching import iou
from track_fixes import merge_cross_group, rejoin
from tracking_logic import LineCounter, bottom_centre
from vehicle_groups import GROUPS

IMGSZ = 960
RESULTS = track.ROOT / "results"
CLIP_B = "5009674-hd_1920_1080_25fps.mp4"
OLD_B = {"line": [[0.0, 0.70], [1.0, 0.70]], "direction": {"down": "towards camera", "up": "away from camera"}}
EXAMPLES = 5


def old_count(observations, config, width, height):
    """The counting rule before this review: raw points, first crossing wins."""
    counter = LineCounter(*track.line_pixels(config, width, height), count.MARGIN * height)
    out = []
    for o in observations:  # already in frame order
        side = counter.update(o["track_id"], bottom_centre(o["box"]))
        if side is not None:
            out.append({**o, "direction": counter.direction_name(side, config["direction"])})
    return out


def new_count(observations, config, width, height, fps):
    rows = [{**o, "time_s": o["frame"] / fps, **dict(zip(("x1", "y1", "x2", "y2"), o["box"]))}
            for o in observations]
    return count.count_rows(rows, config, width, height, fps)


def buffer_config(frames):
    """A temporary copy of the tracker config with a different track_buffer."""
    text = track.TRACKER.read_text(encoding="utf-8")
    current = next(line for line in text.splitlines() if line.startswith("track_buffer:"))
    path = Path(tempfile.gettempdir()) / f"bytetrack_{frames}.yaml"
    path.write_text(text.replace(current, f"track_buffer: {frames}"), encoding="utf-8")
    return path


def not_found(before, after, fps):
    """Crossings in `before` with no crossing at about the same time and place in `after`."""
    left = list(after)
    missing = []
    for b in before:
        hit = next((a for a in left if a["direction"] == b["direction"]
                    and abs(a["frame"] - b["frame"]) <= fps and iou(a["box"], b["box"]) > 0.3), None)
        if hit:
            left.remove(hit)
        else:
            missing.append(b)
    return missing


def save_rejoin_examples(joins):
    folder = RESULTS / "rejoins"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    saved = []
    chosen = random.Random(42).sample(joins, min(EXAMPLES, len(joins)))
    for number, (name, fps, j) in enumerate(chosen, 1):
        capture = track.open_video(track.ROOT / "data" / "clips" / name)
        boxes = [j["last"]["box"], j["next"]["box"]]
        x1, y1 = (int(max(min(b[i] for b in boxes) - 120, 0)) for i in (0, 1))
        x2, y2 = (int(max(b[i] for b in boxes) + 120) for i in (2, 3))
        halves = []
        for key, label in (("last", f"before: id {j['first']}"), ("next", f"after: id {j['second']}")):
            o = j[key]
            capture.set(cv2.CAP_PROP_POS_FRAMES, o["frame"])
            ok, frame = capture.read()
            if not ok:
                raise ValueError(f"Cannot read frame {o['frame']} of {name}")
            a, b, c, d = (int(v) for v in o["box"])
            cv2.rectangle(frame, (a, b), (c, d), (0, 255, 255), 3)
            crop = frame[y1:y2, x1:x2]
            crop = cv2.resize(crop, None, fx=600 / crop.shape[1], fy=600 / crop.shape[1])
            text = f"#{number} {label} {j['group']} t={o['frame'] / fps:.2f}s"
            for colour, weight in (((0, 0, 0), 5), ((255, 255, 255), 1)):
                cv2.putText(crop, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, weight, cv2.LINE_AA)
            halves.append(crop)
        capture.release()
        target = folder / f"{number}_{Path(name).stem}_{j['first']}-{j['second']}.jpg"
        cv2.imwrite(str(target), np.hstack([halves[0], np.full((halves[0].shape[0], 8, 3), 255, np.uint8),
                                            halves[1]]))
        saved.append(target.relative_to(track.ROOT).as_posix())
    return saved


def main():
    table, all_joins, lost_rows, merge_rows = [], [], [], []
    for name, config in count.usable_clips().items():
        path = track.ROOT / "data" / "clips" / name
        fps, width, height = track.video_info(path)
        old_config = OLD_B if name == CLIP_B else config

        def add(stage, observations, crossings, merged=0, rejoined=0):
            stats = track.track_stats(observations, fps)
            row = {"clip": name, "stage": stage, **stats, "merged": merged, "rejoined": rejoined}
            for direction in dict.fromkeys(c["direction"] for c in crossings) or [""]:
                groups = [c["group"] for c in crossings if c["direction"] == direction]
                table.append({**row, "direction": direction or "none",
                              **{g: groups.count(g) for g in GROUPS}, "total": len(groups)})

        before_obs = track.vote_groups(track.track_frames(path, IMGSZ)[0])
        before = old_count(before_obs, old_config, width, height)
        add("0 before", before_obs, before)
        if name == CLIP_B:
            add("0 before, new line", before_obs, old_count(before_obs, config, width, height))
        merged, merges = merge_cross_group(before_obs)
        add("1 + merge", merged, old_count(merged, config, width, height), len(merges))
        joined, joins = rejoin(merged, fps)
        add("2 + rejoin", joined, old_count(joined, config, width, height), len(merges), len(joins))
        after = new_count(joined, config, width, height, fps)
        add("3 + new counting (after)", joined, after, len(merges), len(joins))

        # Tried and rejected: longer track_buffer, with all the other fixes applied.
        for frames in (60, 90):
            obs, m, j = track.apply_fixes(track.track_frames(path, IMGSZ, buffer_config(frames))[0], fps)
            add(f"x buffer {frames} + all fixes (not used)", obs,
                new_count(obs, config, width, height, fps), len(m), len(j))

        all_joins += [(name, fps, j) for j in joins]
        merge_rows += [{"clip": name, **m} for m in merges]
        track.write_outputs(path, IMGSZ, joined)

        # What disappeared because of the counting/tracking changes, on the SAME line.
        same_line = old_count(before_obs, config, width, height)
        lost = not_found(same_line, after, fps)
        gained = not_found(after, same_line, fps)
        for number, c in enumerate(lost, 1):
            c.update(number=number, time_s=c["frame"] / fps)
        count.save_crops(path, config, lost, RESULTS / "lost_crossings" / path.stem)
        lost_rows.append({"clip": name, "lost": len(lost), "gained": len(gained),
                          "lost_groups": ", ".join(c["group"] for c in lost)})

    write_line_only(track.ROOT / "data" / "clips" / CLIP_B, count.usable_clips()[CLIP_B])
    count.count_all([IMGSZ])
    examples = save_rejoin_examples(all_joins)

    with open(RESULTS / "review_960.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=table[0])
        writer.writeheader()
        writer.writerows(table)
    text = "\n\n".join([
        "# Part B review at imgsz 960 (not checked against hand counts)",
        md_table(list(table[0]), [list(r.values()) for r in table]),
        "## Crossings lost and gained against the old rules, on the same line",
        md_table(list(lost_rows[0]), [list(r.values()) for r in lost_rows]),
        "## Merged tracks",
        md_table(list(merge_rows[0]), [list(r.values()) for r in merge_rows]) if merge_rows else "none",
        f"## Rejoins: {len(all_joins)} in total, examples",
        "\n".join(f"- {e}" for e in examples),
    ])
    (RESULTS / "review_960.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
