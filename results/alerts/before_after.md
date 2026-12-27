# Public alerts in the same trips, before and after (all SIMULATED)

Made by `scripts/compare_alerts.py`. Its first lines say how the trips are made and what this does not show.

| trip | starts before | starts after | stops before | stops after | moves after |
|---|---|---|---|---|---|
| Demo North Clinic to Demo South Hospital, our route, 8.5 km | 10 | 1 | 10 | 1 | 40 |
| Demo North Clinic to Demo South Hospital, another way, 8.5 km | 10 | 1 | 10 | 1 | 43 |
| Demo North Clinic to Demo Trauma Hospital, our route, 8.6 km | 8 | 1 | 8 | 1 | 52 |
| Demo North Clinic to Demo Trauma Hospital, another way, 9.2 km | 12 | 1 | 12 | 1 | 54 |
| Demo West Nursing Home to Demo Trauma Hospital, our route, 7.0 km | 8 | 1 | 8 | 1 | 34 |
| Demo West Nursing Home to Demo Trauma Hospital, another way, 7.0 km | 8 | 2 | 8 | 2 | 33 |
| Demo North Clinic to Demo East Heart Centre, our route, 6.1 km | 6 | 1 | 6 | 1 | 30 |
| Demo North Clinic to Demo East Heart Centre, another way, 6.7 km | 8 | 1 | 8 | 1 | 30 |
| Demo West Nursing Home to Demo East Heart Centre, our route, 8.8 km | 12 | 1 | 12 | 1 | 51 |
| Demo West Nursing Home to Demo East Heart Centre, another way, 9.9 km | 13 | 1 | 13 | 1 | 53 |
| Demo North Clinic to Demo Southwest Hospital, our route, 9.9 km | 10 | 2 | 10 | 2 | 45 |
| Demo North Clinic to Demo Southwest Hospital, another way, 9.9 km | 10 | 2 | 10 | 2 | 44 |
| **all 12 trips** | **115** | **15** | **115** | **15** | 509 |

| | before | after |
|---|---|---|
| places an area was put | 115 | 524 |
| ... that the ambulance then never drove through | 21 | 53 |
| ... put within 100 m of an earlier one | 5 | 0 |
| steps from one place to the next so long that the two circles do not touch | 68 | 20 |
| share of the trip with an area running, average | 98% | 97% |

Why alerts ended before: the ambulance has passed 84; the ambulance left the estimated route 26; the emergency is over 5.

Why alerts ended after: the ambulance has passed 7; the emergency is over 8.
