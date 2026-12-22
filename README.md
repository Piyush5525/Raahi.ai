# Raahi.ai

Traffic-aware ambulance routing for Delhi. This folder holds **System 1, Part A: vehicle detection**
(no tracking, training or API yet).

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

The default is `imgsz 1280`. On the 100 test images, `imgsz 640` (the training size) scored a higher
mAP, with higher precision but lower two-wheeler and bicycle recall. Compare both before relying on one.

## Limits of the test

- Images are from Bengaluru CCTV cameras, not Delhi.
- The dataset was captured 06:00-18:00, so night performance is untested.
- 100 images; bus, van, bicycle and other have very few examples.

## Credits and licences

UVH-26 by AIM @ IISc ([paper](https://arxiv.org/abs/2511.02563)): dataset CC BY 4.0, weights Apache 2.0.
Ultralytics YOLO is AGPL-3.0.
