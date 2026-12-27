# Known limits

This is a local demo, not a product. It has not been tested with ambulances, drivers or operators.

## Real, simulated, assumed

| | |
|---|---|
| Real | Road map, turn restrictions and hospital names (OpenStreetMap). Bus positions (Delhi Transport Stack), from a short recording. |
| Simulated | Ambulance position. Every report and decision in the tests and demo. Partial-closure slow factor in the browser tests. |
| Assumed | Speeds where there is no data, the slow factor for partial roads, thresholds in `backend/config/` (provisional). |

## Travel time

- Speeds are **bus** speeds with likely stop time taken out. No ambulance speed has been measured.
- Most of each route uses road-type medians, not a measurement of that road
  ([shares](../../backend/results/route/bench_report.md)). Old bus data is not treated as recent.
- No signal delays or queue lengths are modelled.

## Routing

- 5 km around AIIMS only. Outside it: "not supported".
- No U-turns except at dead ends, so a closure on the road being driven can mean "no legal route".
- Many routes still pass a gate ([numbers](../../backend/results/route/bench_report.md)), mostly because no gate-free way exists.
  A gate counts as locked if OpenStreetMap tags it `locked=yes` or an operator marks it locked. The tag can be old or
  wrong in either direction, and an untagged gate can be locked. A locked gate blocks until it is marked open.
- A gate's label names the road and the nearest mapped place; a shop or building name may mean little to a driver.
  The names are as OpenStreetMap has them, in English or the local script.
- Wrong way is judged from positions only, after at least 12 of them, and not below about 2 m/s. With very noisy GPS a
  standing vehicle can still be judged wrong ([SIMULATED noise](../../backend/results/app/wrong_way_report.md)).
- OpenStreetMap may be wrong or out of date.

## Reports

- System 5 merges by distance and time; reports with unknown direction are only linked.
- Camera detection (Systems 1 and 2) sees vehicles only, and no live camera is connected to the demo.

## Server and screens

- One process, one computer, `127.0.0.1` only, no HTTPS. Not for a network.
- Built for a handful of trips. With 20 [simulated trips](../../backend/results/app/load_report.md), publishing a closure takes
  about 2 seconds, and position updates wait meanwhile.
- After a restart, a trip resumes from its last saved position until a new one arrives.
- Login lock-out is by name, so anyone on this computer can lock a name for a minute.
- **The Hindi text and voice have not been checked by a person.** Voice depends on the browser having the voice.
- Screens were tested in Microsoft Edge only, at 390 px and 1366 px wide. No screen reader was run.
