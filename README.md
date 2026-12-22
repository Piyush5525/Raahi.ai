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
.\.venv\Scripts\python.exe src\count.py                            # results\counts.csv + line previews
.\.venv\Scripts\python.exe src\compare_sizes.py                    # every usable clip at 640, 960, 1280
```

- Duplicate boxes are removed with NMS inside each group (IoU 0.5), before tracking
  ([comparison](results/duplicate_fix.md)).
- Provisional default: `imgsz 960`, group NMS 0.5, `track_buffer` 30 (`config/bytetrack.yaml`).
- A track's group is the majority vote over all its frames.
- After tracking: double tracks of one vehicle are merged and broken tracks are rejoined
  (`src/track_fixes.py`). A crossing counts only for tracks of 0.5 s or more that start on one side
  of the line and end on the other.
- `src/review_fixes.py` reruns every clip step by step ([review](results/review_960.md)) and saves one
  crop per counted vehicle in `results/crossings/`.
- Counting accuracy is **not yet measured**: fill `results/manual_count.csv` by watching
  `results/videos/*_line_only.mp4`, then run `src/compare_counts.py`.
- `results/size_comparison.md` predates these fixes.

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
