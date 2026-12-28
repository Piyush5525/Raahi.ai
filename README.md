# Raahi.ai

| folder | what is in it |
|---|---|
| [frontend](frontend) | `apps` (the main screens: web, phone, desktop), `web` (the earlier screens), `e2e` (browser tests), `handoff` (all that is needed to build the new screens), screenshots |
| [backend](backend) | `src` (server, rules, roads), `config`, `scripts`, `tests`, `data` (this computer only), `.env` (passwords and keys) |
| [ML](ML) | `src` (AI readers, vehicle detection), `scripts`, `data`, `models` (this computer only), `config`, `tests`, `results` |
| [other](other) | `docs`, decisions, progress |

**Main screens (28 December 2026):** http://127.0.0.1:8000/ for all six roles, on the Gurugram map. [How they fit together](other/docs/FRONTEND_BACKEND_INTEGRATION.md), [API table](other/docs/API_COMPATIBILITY.md), [live traffic](other/docs/MAPBOX_TRAFFIC_REPORT.md), [browser test](other/docs/BROWSER_TEST_REPORT.md), [what a person must do](other/docs/REMAINING_MANUAL_WORK.md).
It starts without any made-up data: [where each value comes from](other/docs/REAL_DATA_AUDIT.md), [audit](other/docs/PHASE_4_AUDIT.md), [security](other/docs/SECURITY_AUDIT.md), [costs](other/docs/API_COST_REPORT.md).

**Gurugram V1 (28 December 2026):** five hospitals on a 2D and a 3D map, at `/gurugram/`. [Setup](other/docs/LOCAL_SETUP.md), [architecture](other/docs/V1_ARCHITECTURE.md), [audit](other/docs/V1_AUDIT.md), [status](other/docs/DEPENDENCY_STATUS.md), [what a person must do](other/docs/MANUAL_REQUIREMENTS.md), [bus data audit](other/docs/DATASET_AUDIT.md).

Run every command from this folder. New here? Read [START_HERE.md](START_HERE.md).

**The plan has changed (27 December 2026).** Raahi.ai now cuts the time of the whole patient transfer, from the referral at one
hospital to the handover at the next. Google Maps does the navigation. The new backend is in `backend/src/workflow*.py`; its rules are in
`backend/config/workflow.yaml`, the city in `backend/config/pilot.yaml`, the fictional demo data in `backend/config/demo_transfer.yaml`.
Screens: [frontend/handoff](frontend/handoff/README.md). ML: [ML/README.md](ML/README.md). Try it with
`backend\scripts\run_workflow.py`. Backend test results: [other/docs/backend_test_plan.md](other/docs/backend_test_plan.md).

The rest of this file describes the earlier routing demo, whose engine now only estimates arrival times.

Traffic-aware ambulance routing for Delhi: a local demo for the 5 km around AIIMS. A SIMULATED ambulance follows a
route, a report arrives, an operator verifies a closure, and the ambulance is rerouted on screen and by voice.
**ETAs are estimates, not validated for ambulances.** Not for real use: see [known limits](other/docs/limits.md).

## Run the demo (Windows, PowerShell)

Needs Python 3.12, Node.js 24 and a browser (tested in Microsoft Edge). Run from this folder.

```powershell
# once: packages, road map, turn restrictions and hospitals (downloads from OpenStreetMap)
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe backend\src\roads.py
.\.venv\Scripts\python.exe backend\src\route_map.py fetch

# every time
.\.venv\Scripts\python.exe start.py --city delhi
```

`start.py` builds the screens the first time, then prints the two addresses:
driver app `http://127.0.0.1:8000/drive/`, operator dashboard `http://127.0.0.1:8000/ops/`. Demo passwords are made
on the first start and written to `backend\.env` (`RAAHI_DEMO_PASSWORD_...`).

Without bus recordings every road speed is a labelled assumption. To use bus speeds, see
[Pilot area](#pilot-area-roads-and-live-buses) below (needs a Delhi Transport Stack key).

- [Demo script, under 3 minutes](other/docs/demo_script.md), [architecture](other/docs/architecture.md),
  [known limits](other/docs/limits.md), [storage plan](other/docs/storage.md)
- [Speed with 20 simulated trips](backend/results/app/load_report.md), [screenshots](frontend/results/e2e/)

### Tests

```powershell
.\.venv\Scripts\python.exe -m pytest            # rules, routing, backend
.\.venv\Scripts\python.exe -m pytest frontend/e2e        # the screens in Edge, after start.py has built them once
.\.venv\Scripts\python.exe backend\src\load_check.py    # 20 simulated trips at once
```

The rest of this file describes the parts, in the order they were built.

## System 1: vehicle detection, tracking and counting

### Setup (Windows, PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ML\src\download_weights.py   # UVH-26 YOLOv11-S, about 57 MB
.\.venv\Scripts\python.exe ML\src\download_data.py      # MV val labels + 100 images
```

The full UVH-26 dataset is about 90 GB. The script downloads only the files it names.

## Use

```powershell
.\.venv\Scripts\python.exe ML\src\detect.py <image | folder | video> --out ML\results\detect
.\.venv\Scripts\python.exe ML\src\evaluate.py
```

`detect.py` writes annotated media and `detections.csv`
(`frame, class, group, confidence, x1, y1, x2, y2`). For images, `frame` is the file name.

## Tracking and counting

Put videos in `ML/data/clips/`, then:

```powershell
.\.venv\Scripts\python.exe ML\src\check_clips.py                      # resolution, FPS, camera motion, previews
# add each clip's line, direction and verdict to ML\config\clips.yaml
.\.venv\Scripts\python.exe ML\src\track.py ML\data\clips\x.mp4 --imgsz 960  # annotated video + track CSV
.\.venv\Scripts\python.exe ML\src\count.py                            # live counting, ML\results\counts.csv + crops
.\.venv\Scripts\python.exe ML\src\count.py --check-causal             # half a video gives the same crossings
.\.venv\Scripts\python.exe ML\src\compare_counts.py                   # hand counts vs model
```

- Counting is **live**: each decision uses the current and past frames only. Group NMS (IoU 0.5),
  ByteTrack (buffer 30), a 3-frame median of the box's bottom centre, a 1% dead zone, one count per ID,
  and the majority group seen so far.
- `--offline` first merges double tracks and rejoins broken ones (`ML/src/track_fixes.py`). Off by default.
- Default: YOLOv11-S at `imgsz 960`. `--model X` uses the larger weights
  (`python ML\src\download_weights.py X`).
- Hand counts and results: [system1_check.md](ML/results/system1_check.md). **Counting on clip
  `13028616` is not accurate yet.**
- `ML/results/size_comparison.md` and `ML/results/review_960.md` are older, pre-live results.

**Known limit (accepted):** on clip A (`13028616`) live counting finds 38 of 48 vehicles (hand count, itself
provisional). Vehicles hidden while crossing are first tracked already past the line. The clip's line was not
changed. System 1 is accepted as is: YOLOv11-S, `imgsz 960`, live mode.

## Road access (System 2)

Rules only, on live System 1 tracks. Status is `open`, `partial`, `suspected_closed` or `uncertain` (never
`closed`: an operator confirms that), plus `ambulance_access` likely / unlikely / unknown.

```powershell
.\.venv\Scripts\python.exe ML\src\access_run.py          # real clips, normal thresholds
.\.venv\Scripts\python.exe ML\src\access_run.py --demo   # short window, labelled, not a valid decision
.\.venv\Scripts\python.exe ML\src\access_sim.py          # SIMULATED scenarios
```

- Zones in `ML/config/zones.yaml`, thresholds (all **provisional**) in `ML/config/access.yaml`.
- **Only vehicles are seen.** Debris, barricades, water and fallen trees are not detected.
- Real-world accuracy is **not measured**. [Simulated results](ML/results/access_simulated.md), including
  cases the rules get wrong.
- A zone is called blocked only if other traffic has moved in it. A vehicle that stalls in a zone before any
  other traffic uses it is reported as parked, not as a blockage. For this reason the inputs of the
  `one_zone_blocked` and `blockage_clears` scenarios were changed (traffic first, then the stop); their
  expected results were not.
- `unusual_stop` is a separate hint for the operator, never "accident": one vehicle drove in, stayed stopped, and
  other zones still flow. It is silent for queues, on red, with an unknown signal and any queue, and for vehicles
  parked from the start. A single vehicle waiting at an unknown red light can still raise it.
- With the signal unknown, a queue beside moving traffic is `uncertain`, so a real breakdown with a queue
  behind it is not reported as `partial`.

## Possible collision (System 3): EXPERIMENT, NOT USED

**Not part of Raahi.ai's pipeline, and nothing may import it** (a test checks this).

- **Weak results:** at about one false alarm a minute on validation it found only about 20-27 of 105 accidents, and
  within one camera it scores about 0.6-0.7 where 0.5 is no skill.
- **Scene-clue risk:** a model that sees one frame scored as well as the one that sees two seconds, and many training
  clips contain only accident windows, so it may be recognising scenes and not crashes.
- **Non-commercial licence:** the data is CC BY-NC-SA 4.0, and that covers anything trained on it.

Video-based pilot on the real clips of the ACCIDENT dataset. It only says **possible collision** for an operator to
check, never a confirmed accident. [Validation results](ML/results/collision_pilot.md), [excluded clips](ML/results/collision/exclusions.md).

```powershell
.\.venv\Scripts\python.exe ML\src\collision_download.py   # real videos only (4.92 GB), never the synthetic part
.\.venv\Scripts\python.exe ML\src\collision_data.py       # exclusions, splits, leakage check
.\.venv\Scripts\python.exe ML\src\collision_features.py   # DINOv2-small features, resumable
.\.venv\Scripts\python.exe ML\src\collision_train.py      # resumable
.\.venv\Scripts\python.exe ML\src\collision_report.py     # validation only; the test split is not used
```

**Data licence: CC BY-NC-SA 4.0, non-commercial use only, share-alike.** Anything trained on these clips, including
the model weights made here, is for non-commercial use. Dataset:
[picekl/accident](https://www.kaggle.com/datasets/picekl/accident), "ACCIDENT: A Benchmark Dataset for Vehicle
Accident Detection from Traffic Surveillance Videos" by Lukas Picek, Michal Cermak, Marek Hanzl and Vojtech Cermak
([arXiv 2604.09819](https://arxiv.org/abs/2604.09819)). Backbone: DINOv2 ViT-S/14, Apache 2.0.

## Reports (System 5)

Rules only, in memory: no database, no API, no trained model. Plain Python records
([backend/src/reports.py](backend/src/reports.py), [backend/src/incidents.py](backend/src/incidents.py)); System 2 output comes in through
[backend/src/reports_camera.py](backend/src/reports_camera.py) as camera reports.

```powershell
.\.venv\Scripts\python.exe backend\src\reports_sim.py     # SIMULATED merge errors
```

- The operator view ([backend/src/operator_view.py](backend/src/operator_view.py)) shows possible matches on one **card**, limited by
  distance and time. Nothing is merged: each incident keeps its own reports and decisions.
- Only an **operator or authority** can verify, close or reopen. Any number of app or camera reports cannot.
- Priority is a sorting aid with reasons, **not a probability**. Thresholds in `backend/config/reports.yaml` are provisional.
- A missing update never means a road has reopened. Unverified reports expire; verified closures become overdue
  for review.
- Tested on fictional reports only. [Simulated merge errors](backend/results/reports_simulated.md).
- Limits: reports with an unknown direction are only linked, so one event often shows as several incidents;
  two events within 100 m on the same road and direction become one; a reworded copy counts as a new source.

## Pilot area: roads and live buses

5 km around AIIMS, New Delhi (`backend/config/pilot.yaml`).

```powershell
.\.venv\Scripts\python.exe backend\src\roads.py                      # road map -> backend/results/eta/
.\.venv\Scripts\python.exe backend\src\bus_recorder.py start          # runs in this window; Ctrl+C twice, or `stop`
.\.venv\Scripts\python.exe backend\src\bus_recorder.py status
.\.venv\Scripts\python.exe backend\src\bus_recorder.py stop           # from another window
.\.venv\Scripts\python.exe backend\src\bus_recorder.py repair         # makes a damaged status file again from the log; `start` does it too
```

One Ctrl+C is ignored; press it again within 5 seconds to stop. A recorder started before this change still
stops on the first one.

- **Road map data (c) [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.**
  [Report](backend/results/eta/roads_report.md) and [preview](backend/results/eta/roads_preview.png). Most roads have no speed limit
  or lane count mapped.
- **Bus data: [Delhi Transport Stack](https://delhi.transportstack.in)** (Delhi Buses GTFS-RT, DTC and DoT). Its
  licence requires this credit and does not allow redistributing the data on its own, so **recorded data is never
  committed** (git ignores `backend/data/`). The key is `DELHI_GTFS_RT_KEY` in `backend/.env`; vehicle IDs are saved only as salted
  hashes.

### Usual bus speeds (System 4, no training)

At the end of the day, after the recorder has passed the hours you want:

```powershell
.\.venv\Scripts\python.exe backend\src\system4.py update      # new completed hours -> tables, report, 5 previews
```

- Positions are matched to a connected path on the directed map; unclear steps are left unmatched. Segments are
  joined into links of up to about 500 m. Speeds are **bus speeds**, never car or ambulance speeds.
- Tables: `backend/data/eta/system4/summary_15min.parquet` and `usual_speeds.parquet` (not committed). Report:
  `backend/results/eta/system4_report.md`; match previews: `backend/results/eta/previews/` (not committed).
- [Simulated test figures](backend/results/eta/sim_report.md) come from fictional trips, not real data.
- Settings in `backend/config/eta.yaml` are provisional.

## Routing engine

Plain Python, on the same 5 km map. **ETAs are estimates, not validated for ambulances.**

```powershell
.\.venv\Scripts\python.exe backend\src\route_map.py fetch        # once: restrictions, hospitals, place names (OpenStreetMap)
.\.venv\Scripts\python.exe backend\src\route_demo.py             # SIMULATED trip -> backend/results/route/demo.html
.\.venv\Scripts\python.exe backend\src\route_bench.py            # A* vs Dijkstra, timings, speed sources
.\.venv\Scripts\python.exe backend\tests\test_route.py           # expected-vs-actual scenario table
```

- A verified closure or a banned turn is never used. Unverified reports only warn.
- Speeds per road: recent bus, else usual bus, else road-type median, else an assumption (`backend/config/route.yaml`).
- Hospitals come from OpenStreetMap and say nothing about beds or readiness.
- Reports: [scenarios](backend/results/route/cases_report.md), [pilot map](backend/results/route/bench_report.md).

## Traffic and automatic rerouting

The driver is kept on the route with the shortest time that can be relied on. Times are estimates, not validated.

- **Speed sources, best first:** SIMULATED traffic set in the demo; bus speed of the last 30 minutes (the recorder
  must be running a version that writes `backend/data/delhi_bus/live/recent.pq`); usual bus speed; road-type median; assumption.
  TomTom is not used: see [other/docs/tomtom_terms.md](other/docs/tomtom_terms.md).
- **Rerouting:** every 30 s and after any change. A route at least 60 s faster on two checks is taken, then at least
  2 minutes pass before another such change. A confirmed closure changes it at once. One unconfirmed report only
  offers the faster route, and a report that states no direction only warns. A slowdown far ahead counts for less, because it may be gone on arrival, and an
  unconfirmed report must promise a bigger saving. Numbers are in `backend/config/route.yaml`; some are assumptions,
  others were tuned on simulated trips.
- **Demo:** Demo controls on the driver screen, "SIMULATED traffic": pick a road ahead, Slow or Heavy.
- **Comparison (simulated):** `python backend/src/reroute_compare.py tune` (300 trips), then `python backend/src/reroute_compare.py test` (500 new trips). Results in `backend/results/reroute/`.
- **Hospitals:** `backend/config/hospitals_checked.yaml` is for a person to check; nothing in it is verified.

## AI report reader (optional)

Turns a short message in English, Hindi or Hinglish into a filled report form, which the driver checks and sends. It
only fills the form: it never verifies, closes or reopens a road. Without the model the plain form still works.

```powershell
# once: about 7.6 GB, Apache-2.0
.\.venv\Scripts\hf.exe download Qwen/Qwen3-4B --revision 1cfa9a7208912126459214e8b04321603b3df60c --local-dir ML\models\llm\Qwen3-4B
.\.venv\Scripts\python.exe ML\src\report_eval.py dev      # score on the development reports
```

Results on 80 fictional reports are in `ML/results/report_reader/`. They were written by the same author as the reader,
so fill in `ML/tests/my_reports.csv` with your own reports for an independent check.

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

See [ML/results/summary.md](ML/results/summary.md) and `ML/results/metrics.csv`.

The Part A results are at `imgsz 1280`. On the 100 test images, `imgsz 640` (the training size) scored a
higher mAP, with higher precision but lower two-wheeler and bicycle recall. The current default is 960.

## Limits of the test

- Images are from Bengaluru CCTV cameras, not Delhi.
- The dataset was captured 06:00-18:00, so night performance is untested.
- 100 images; bus, van, bicycle and other have very few examples.

## Credits and licences

UVH-26 by AIM @ IISc ([paper](https://arxiv.org/abs/2511.02563)): dataset CC BY 4.0, weights Apache 2.0.
Ultralytics YOLO is AGPL-3.0.
