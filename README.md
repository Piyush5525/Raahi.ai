# Raahi.ai

Traffic-aware ambulance routing for Delhi. This folder holds **System 1: vehicle detection (Part A)
and tracking + line counting (Part B)**. No training or API yet.

## Setup (Windows, PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\download_weights.py   # UVH-26 YOLOv11-S, about 57 MB
.\.venv\Scripts\python.exe src\download_data.py      # MV val labels + 100 images
```

The full UVH-26 dataset is about 90 GB. The script downloads only the files it names.

## Use

```powershell
.\.venv\Scripts\python.exe src\detect.py <image | folder | video> --out results\detect
.\.venv\Scripts\python.exe src\evaluate.py
.\.venv\Scripts\python.exe -m pytest tests
```

`detect.py` writes annotated media and `detections.csv`
(`frame, class, group, confidence, x1, y1, x2, y2`). For images, `frame` is the file name.

## Tracking and counting

Put videos in `data/clips/`, then:

```powershell
.\.venv\Scripts\python.exe src\check_clips.py                      # resolution, FPS, camera motion, previews
# add each clip's line, direction and verdict to config\clips.yaml
.\.venv\Scripts\python.exe src\track.py data\clips\x.mp4 --imgsz 960  # annotated video + track CSV
.\.venv\Scripts\python.exe src\count.py                            # live counting, results\counts.csv + crops
.\.venv\Scripts\python.exe src\count.py --check-causal             # half a video gives the same crossings
.\.venv\Scripts\python.exe src\compare_counts.py                   # hand counts vs model
```

- Counting is **live**: each decision uses the current and past frames only. Group NMS (IoU 0.5),
  ByteTrack (buffer 30), a 3-frame median of the box's bottom centre, a 1% dead zone, one count per ID,
  and the majority group seen so far.
- `--offline` first merges double tracks and rejoins broken ones (`src/track_fixes.py`). Off by default.
- Default: YOLOv11-S at `imgsz 960`. `--model X` uses the larger weights
  (`python src\download_weights.py X`).
- Hand counts and results: [system1_check.md](results/system1_check.md). **Counting on clip
  `13028616` is not accurate yet.**
- `results/size_comparison.md` and `results/review_960.md` are older, pre-live results.

**Known limit (accepted):** on clip A (`13028616`) live counting finds 38 of 48 vehicles (hand count, itself
provisional). Vehicles hidden while crossing are first tracked already past the line. The clip's line was not
changed. System 1 is accepted as is: YOLOv11-S, `imgsz 960`, live mode.

## Road access (System 2)

Rules only, on live System 1 tracks. Status is `open`, `partial`, `suspected_closed` or `uncertain` (never
`closed`: an operator confirms that), plus `ambulance_access` likely / unlikely / unknown.

```powershell
.\.venv\Scripts\python.exe src\access_run.py          # real clips, normal thresholds
.\.venv\Scripts\python.exe src\access_run.py --demo   # short window, labelled, not a valid decision
.\.venv\Scripts\python.exe src\access_sim.py          # SIMULATED scenarios
```

- Zones in `config/zones.yaml`, thresholds (all **provisional**) in `config/access.yaml`.
- **Only vehicles are seen.** Debris, barricades, water and fallen trees are not detected.
- Real-world accuracy is **not measured**. [Simulated results](results/access_simulated.md), including
  cases the rules get wrong.
- A zone is called blocked only if other traffic has moved in it. A vehicle that stalls in a zone before any
  other traffic uses it is reported as parked, not as a blockage. For this reason the inputs of the
  `one_zone_blocked` and `blockage_clears` scenarios were changed (traffic first, then the stop); their
  expected results were not.
- With the signal unknown, a queue beside moving traffic is `uncertain`, so a real breakdown with a queue
  behind it is not reported as `partial`.

## Groups

| group | classes |
|---|---|
| car | Hatchback, Sedan, SUV, MUV |
| two_wheeler | Two-wheeler |
| auto | Three-wheeler |
| bus | Bus, Mini-bus |
| truck | Truck, LCV |
| van | Van, Tempo-traveller |
| bicycle | Bicycle |
| other | Other |

## Results

See [results/summary.md](results/summary.md) and `results/metrics.csv`.

The Part A results are at `imgsz 1280`. On the 100 test images, `imgsz 640` (the training size) scored a
higher mAP, with higher precision but lower two-wheeler and bicycle recall. The current default is 960.

## Limits of the test

- Images are from Bengaluru CCTV cameras, not Delhi.
- The dataset was captured 06:00-18:00, so night performance is untested.
- 100 images; bus, van, bicycle and other have very few examples.

## Credits and licences

UVH-26 by AIM @ IISc ([paper](https://arxiv.org/abs/2511.02563)): dataset CC BY 4.0, weights Apache 2.0.
Ultralytics YOLO is AGPL-3.0.
