# Routing engine on the pilot map

500 random pairs of road nodes (seed 1). Bus speeds as of 23 Dec 03:00 UTC. ETAs are estimates, not validated for ambulances.

## Rules loaded

- turn restrictions: {'applied': 38, 'not needed: uses a road that is not in this map': 21}; 37 banned edge sequences
- directed segments not used: {'barrier': 38, 'no access': 36, 'banned turn inside': 1}

## A* against Dijkstra

- routes found: 497; no route: 3
- cost mismatches: 0 (largest difference 0.000000 s)
- paths breaking a turn ban, one-way, U-turn or access rule: 0

## Gates

| | gates treated as open | tag locked=yes ignored | tag locked=yes blocked (now) |
|---|---|---|---|
| trips with a route | 500 | 500 | 497 |
| routes passing a gate | 243 | 143 | 140 |

- blocking tagged-locked gates: 3 trips lose their route (3 of them say so); 0 routes change, added time none

Compared with gates treated as open:

- gate points on the routing map: 912; tagged private or no access: 205; tagged locked: 66
- routes passing a gate, before (gates treated as open): 243 of 500
- routes passing a gate, after: 140 of 497
- of the routes that passed a gate before, now gate-free: 100
- still passing a gate because no gate-free route exists: 129; because the gate-free route adds more than 180 s: 11
- routes passing a private gate: before 37, after 6 (only where the trip starts or ends inside)
- private gates passed by a trip that neither starts nor ends inside: 0
- trips that had a route before and have none now: 3
- routes that changed: 132; added time (estimate): median 27 s, 95th percentile 142 s, largest 177 s
- changed routes that add more than 180 s (a private gate may not be used): 0

## Calculation time

- A*, one route: 76 ms median, 244 ms at the 95th percentile
- Dijkstra, one route: 121 ms median, 296 ms at the 95th percentile
- full answer (route, turns, alternatives): 311 ms median, 684 ms at the 95th percentile
- alternatives offered: none 29, one 67, two 401

## Speed source, share of route length

| source | share |
|---|---|
| a recent bus | 11.2% |
| b usual bus | 0.0% |
| c road-type median | 79.6% |
| d assumption | 9.2% |

## One segment closed in the middle of each route

- new route found: 497; no legal route: 0
- answers that used the closed segment: 0
