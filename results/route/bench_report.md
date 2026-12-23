# Routing engine on the pilot map

500 random pairs of road nodes (seed 1). Bus speeds as of 23 Dec 03:00 UTC. ETAs are estimates, not validated for ambulances.

## Rules loaded

- turn restrictions: {'applied': 38, 'not needed: uses a road that is not in this map': 21}; 37 banned edge sequences
- directed segments not used: {'barrier': 38, 'no access': 36, 'banned turn inside': 1}

## A* against Dijkstra

- routes found: 500; no route: 0
- cost mismatches: 0 (largest difference 0.000000 s)
- paths breaking a turn ban, one-way, U-turn or access rule: 0

## Gates

- gate points on the routing map: 912; tagged private or no access: 205; tagged locked: 66
- routes passing a gate, before (gates treated as open): 243 of 500
- routes passing a gate, after: 143 of 500
- of the routes that passed a gate before, now gate-free: 100
- still passing a gate because no gate-free route exists: 132; because the gate-free route adds more than 180 s: 11
- routes passing a private gate: before 37, after 7 (only where the trip starts or ends inside)
- private gates passed by a trip that neither starts nor ends inside: 0
- trips that had a route before and have none now: 0
- routes that changed: 134; added time (estimate): median 26 s, 95th percentile 141 s, largest 177 s
- changed routes that add more than 180 s (a private gate may not be used): 0

## Calculation time

- A*, one route: 81 ms median, 263 ms at the 95th percentile
- Dijkstra, one route: 131 ms median, 325 ms at the 95th percentile
- full answer (route, turns, alternatives): 334 ms median, 740 ms at the 95th percentile
- alternatives offered: none 29, one 67, two 404

## Speed source, share of route length

| source | share |
|---|---|
| a recent bus | 11.2% |
| b usual bus | 0.0% |
| c road-type median | 79.6% |
| d assumption | 9.2% |

## One segment closed in the middle of each route

- new route found: 500; no legal route: 0
- answers that used the closed segment: 0
