# Audit of the recorded bus positions (28 December 2026)

Question: are the recordings in `data/delhi_bus/live` useful for Raahi.ai V1 in Gurugram?

## Answer

**No. Not one of the 1,099,268 records is in Gurugram.** The nearest is 6.7 km outside the city. The recorder was set to keep only buses within 5 km of AIIMS in Delhi and threw the rest away. It worked as it was told to; the place was chosen for the earlier Delhi plan.

Nothing in V1 should use this data: no speeds, no traffic, no travel times. It stays useful for testing the program code and for the earlier Delhi work.

![Where the records are](../../backend/results/v1/bus_coverage.png)

## 1. Files

| file | what it is |
|---|---|
| 44 files `buses_<date>T<hour>Z.parquet` | the recordings, one file for each hour (UTC) |
| `recent.pq` | the last 20 minutes again, for the app; all 1,329 rows are also in the hourly files, so not counted |
| `recorder.log` | one line for each request |
| `status.json`, `status.damaged-...json` | state of the recorder |

Each row: bus code (scrambled, so no real vehicle number), route, trip, latitude, longitude, speed field, direction, time of the position, time of the request.

## 2. Numbers

| what | result |
|---|---|
| Records | **1,099,268**. The 183,421 on the status page are only the last session, from 27 December, 18:07 |
| Against the recorder's own log | same number: no row lost |
| Vehicles | 3,560 |
| Routes / trips | 835 / 30,083 |
| First and last position (India time) | 23 December 2026, 07:02 to 28 December 2026, 04:41 |
| From first to last request | 117.5 hours |
| **Really recorded** | **37.6 hours** (32%) |
| Requests | 4,515 good, 6 failed |
| Duplicates | 23 fully the same; 30 with the same bus and time |
| Missing values | direction: missing in every row. All other fields: none |
| Impossible or zero coordinates | 0 |
| Wrong times | 135 positions from the future, 1,895 older than 5 minutes. Usual age 37 seconds |
| Still jumps over 100 km/h | 222 of 957,818 steps |

Gaps over 90 seconds (India time): 13. The large ones:

| from | to | length |
|---|---|---|
| 24 Dec 19:26 | 27 Dec 18:07 | 70.7 hours |
| 23 Dec 09:07 | 23 Dec 14:25 | 5.3 hours |
| 24 Dec 16:40 | 24 Dec 18:39 | 2.0 hours |
| 23 Dec 21:29 | 23 Dec 21:59 | 30 minutes |
| 27 Dec 21:36 | 27 Dec 22:05 | 29 minutes |
| 23 Dec 15:56 | 23 Dec 16:19 | 23 minutes |
| 24 Dec 00:53 | 24 Dec 01:08 | 15 minutes |
| 23 Dec 07:18 | 23 Dec 07:29 | 10 minutes |

The other five are 2 to 3 minutes. The recorder has been stopped since 28 December, 04:41 (its log says: Ctrl+C pressed twice). It was not started again.

## 3 to 5. Gurugram

Boundary: OpenStreetMap relation [10398244](https://www.openstreetmap.org/relation/10398244), "Gurgaon", level 6, 333 km², one valid polygon. OpenStreetMap has no outline of the Municipal Corporation, so this is the nearest official-type area; it is larger than the corporation. The whole district ([3577685](https://www.openstreetmap.org/relation/3577685), 1,253 km²) was tested too, so the result does not depend on the choice.

| what | result |
|---|---|
| Records inside Gurugram city | **0** |
| Records inside Gurugram district | **0** |
| Records outside | 1,099,268 |
| Usable | **0.0%** |
| Different buses inside Gurugram | 0 |
| Gurugram roads with a record within 25 m | 0 of 1,412 km (roads drawn on our map) |

## 6. Is there enough data?

| use | Gurugram | the area around AIIMS |
|---|---|---|
| Road speed | no data | bus speed on bus roads only |
| Traffic jams | no data | a hint only: a slow bus may be at a stop, not in a jam |
| Usual patterns by hour and day | no data | no: each hour was seen on 1 to 3 days, and the only weekend part is Sunday evening |
| Travel time | no data | for buses only, first tests in `backend/results/eta` |

Delhi numbers must not be moved to Gurugram. Roads, signals and traffic are different.

## 7. Speeds, with stops and GPS errors taken out

This was done on the Delhi records only to test the method. **These are bus speeds in Delhi. They are not ambulance speeds and not Gurugram speeds.**

How: two positions of the same bus on the same trip, 8 to 60 seconds apart. Jumps over 100 km/h removed. Under 15 m between two positions counts as standing (a standing bus seems to move 3.5 m, in one of ten cases more than 10 m). Standing within 40 m of a bus stop counts as waiting at the stop.

| Delhi buses, all hours | km/h |
|---|---|
| everything | 12.0 |
| without waiting at bus stops | 13.0 |
| only while moving | 16.9 |

Buses stand in 30% of the steps; 28% of that is at a mapped bus stop. The rest can be signals, jams, depots or unmapped stops: the data cannot tell which. Distances are straight lines, so speeds are slightly too low.

By time of day, without waiting at stops: 5 am 22 km/h, 8 am 16, 2 pm 10, 6 pm 11, 10 pm 18. Between midnight and 5 am over 70% of the steps are standing, probably parked buses.

**Do not use the feed's own speed field.** It says about 16 for standing buses and about 5 for fast ones. It goes down when the bus goes faster (correlation -0.53), so it is not the speed. The existing Delhi code works out speed from positions and does not use this field.

## 8. Map

`backend/results/v1/bus_coverage.png`, shown above. It shows counts in cells, not single buses.

## 9. Filtered Gurugram file

**None was saved, because it would be empty.** The usage terms would allow a private copy on this computer. [The terms](https://delhi.transportstack.in/termsofuse) (read today) ask for a credit when material is published and refer to the licence of each dataset for changed data. The project's earlier notes say that licence does not allow passing the data on by itself. So recordings stay out of Git.

## What would help Gurugram

1. **The same feed, with a Gurugram area.** Delhi's own timetable has 16 routes that enter the city, 68 stops there and 251 trips a day. Five of these routes are already seen near AIIMS. They use only a few main roads: the brown lines on the map, at most about a sixth of the main road length. It is not known if the feed keeps sending positions beyond the Delhi border: one test request would show it. This gives bus speeds on a few roads, not city traffic.
2. **A Gurugram bus feed** (GMDA city buses). A web search found no open one. Asking GMDA is the way.
3. **TomTom.** It answered at 6 of 6 test points in Gurugram. It is the best source for traffic, but use needs its written permission (`tomtom_terms.md`).

Any recording needs several weeks, with all hours and weekends, before it can show usual patterns.

## How to repeat

```powershell
.\.venv\Scripts\python.exe backend\scripts\bus_audit.py
```

It only reads the recordings. No recording was changed or deleted, the recorder was not started and no model was trained.

Bus data: Delhi Transport Stack (DTC, DIMTS). Boundaries © OpenStreetMap contributors, ODbL 1.0.
