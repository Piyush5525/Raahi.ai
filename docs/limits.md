# Known limits

This is a local demo, not a product. It has not been tested with ambulances, drivers or operators.

## Real, simulated, assumed

| | |
|---|---|
| Real | Road map, turn restrictions and hospital names (OpenStreetMap). Bus positions (Delhi Transport Stack), from a short recording. |
| Simulated | Ambulance position. Every report and decision in the tests and demo. Partial-closure slow factor in the browser tests. |
| Assumed | Speeds where there is no data, the slow factor for partial roads, thresholds in `config/` (provisional). |

## Travel time

- Speeds are **bus** speeds with likely stop time taken out. No ambulance speed has been measured.
- Most of each route uses road-type medians, not a measurement of that road
  ([shares](../results/route/bench_report.md)). Old bus data is not treated as recent.
- No signal delays or queue lengths are modelled.

## Routing

- 5 km around AIIMS only. Outside it: "not supported".
- No U-turns except at dead ends, so a closure on the road being driven can mean "no legal route".
- Gates are passed with a warning, and many routes pass one. This needs a decision.
- A vehicle driving the wrong way within 40 m of its route is not noticed.
- OpenStreetMap may be wrong or out of date.

## Reports

- System 5 merges by distance and time; reports with unknown direction are only linked.
- Camera detection (Systems 1 and 2) sees vehicles only, and no live camera is connected to the demo.

## Server and screens

- One process, one computer, `127.0.0.1` only, no HTTPS. Not for a network.
- Built for a handful of trips. With 20 [simulated trips](../results/app/load_report.md), publishing a closure takes
  about 2 seconds, and position updates wait meanwhile.
- An active trip does not survive a server restart.
- Login lock-out is by name, so anyone on this computer can lock a name for a minute.
- **The Hindi text and voice have not been checked by a person.** Voice depends on the browser having the voice.
- Screens were tested in Microsoft Edge only, at 390 px and 1366 px wide. No screen reader was run.
