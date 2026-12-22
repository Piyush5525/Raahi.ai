# System 1 check (imgsz 960)

## Counts: manual vs model

### 13028616_1920_1080_30fps.mp4

**Note:** Provisional. These hand counts are a SECOND count, made after seeing the model's numbers (first count: car 16, two_wheeler 24, auto 22, truck 2).

| group and direction | manual | before fixes | after fixes | live S | live X |
|---|---|---|---|---|---|
| car towards camera | 8 | 6 | 6 | 7 | 7 |
| two_wheeler towards camera | 16 | 14 | 12 | 13 | 18 |
| auto towards camera | 17 | 12 | 12 | 13 | 16 |
| truck towards camera | 7 | 6 | 6 | 5 | 6 |
| two_wheeler away from camera | 0 | 0 | 0 | 0 | 1 |
| truck away from camera | 0 | 0 | 0 | 0 | 1 |
| TOTAL | 48 | 38 | 36 | 38 | 49 |
| sum of per-group errors | - | 10 | 12 | 10 | 7 |

### 5009674-hd_1920_1080_25fps.mp4

SKIPPED: not counted by hand.

### 853908-hd_1920_1080_25fps.mp4

| group and direction | manual | before fixes | after fixes | live S | live X |
|---|---|---|---|---|---|
| car away from camera | 13 | 10 | 10 | 10 | 9 |
| two_wheeler away from camera | 30 | 30 | 30 | 30 | 30 |
| truck away from camera | 0 | 0 | 0 | 0 | 1 |
| TOTAL | 43 | 40 | 40 | 40 | 40 |
| sum of per-group errors | - | 3 | 3 | 3 | 5 |

A matching total can hide errors that cancel out. Even the per-group error sum cannot see a miss and a false count of the same group.

`--offline` with S: A car 6, two_wheeler 14, auto 12, truck 6 (38); C car 10, two_wheeler 30 (40).

## Causes (live S)

Reviewed by eye by the assistant from contact sheets sampled every 0.5 s. This is not ground truth.
Crops and times: `results/missed/` (`missed.csv`).

| cause | A | C |
|---|---|---|
| never detected | 0 found | 0 |
| track broke | 1 (auto) | 0 |
| tracked but not counted | 9 (2 car, 2 auto, 5 two_wheeler) | 3 (car) |
| wrong group | 3 (two_wheeler as auto, auto as truck, small truck as car) | 0 |
| uncertain | 5 (1 auto, 2 truck, 2 two_wheeler) | 0 |

- A, tracked but not counted: the track's first point is already on or past the line (vehicle hidden
  while crossing, or the line passes through the close, crowded part of the road).
- C: the clip ends while three cars are over the line but their bottom edge is not.
- A by eye, counted plus clear misses: car 8, two_wheeler 19, auto 16, truck 5.
  With the uncertain ones: car 8, two_wheeler 21, auto 17, truck 7. Your count: 8, 16, 17, 7.
- The line starts at x = 0.42; some vehicles pass left of its end.
- Trucks on A: `results/truck_check/`. Seven goods vehicles reach the line area (t01-t07; t01 is on the line
  at the start, t07 seems to pass left of the line), one stops short (t08). The `other_tracks_*` sheets hold
  every other track that S or X ever labelled truck.

## S vs X (live, 960)

| | S | X |
|---|---|---|
| A total (manual 48) | 38 | 49 |
| A sum of per-group errors | 10 | 7 |
| C total (manual 43) | 40 | 40 |
| C sum of per-group errors | 3 | 5 |
| A + C sum of errors | 13 | 12 |
| FPS, range over repeated runs (`fps_runs.csv`) | 23-37 | 16-23 |
| peak VRAM, PyTorch reserved (MiB) | 128 | 386 |
| peak GPU memory, nvidia-smi: during run / before it (MiB) | 1563 / 1348 | 1947 / 1311 |

No out-of-memory, so 640 was not needed. FPS covers detection, NMS, tracking and counting, not video decoding.

X's extra A counts are not all real: one goods carrier is counted twice (#23, #24: boxes overlap 0.82),
by eye one auto twice (#9, #10) and probably one box truck twice (#41, #44), and it reports two "away"
crossings where the hand count has none.

## Recommendation

YOLOv11-S, imgsz 960, live mode: group NMS 0.5, conf 0.1, ByteTrack buffer 30, 3-frame median,
dead zone 1% of frame height. X's error is about the same overall, partly through double counts, and it is
slower and uses more memory.

## Problems left

- **A still fails**: 38 of 48 (two_wheeler 13/16, auto 13/17, truck 5/7).
- Live mode did not change the totals against "before fixes" (A 38, C 40); it removed the use of future frames.
- A car total of 7 against 8 hides a garbage truck counted as car and two missed cars.
- A's hand count is provisional; two_wheeler in particular needs a re-check.
- Line position and counting point were not changed. Both matter for A.
- Clip B is not counted by hand.
