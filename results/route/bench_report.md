# Routing engine on the pilot map

500 random pairs of road nodes (seed 1). Bus speeds as of 23 Dec 03:00 UTC. ETAs are estimates, not validated for ambulances.

## Rules loaded

- turn restrictions: {'applied': 38, 'not needed: uses a road that is not in this map': 21}; 37 banned edge sequences
- directed segments not used: {'barrier': 38, 'no access': 36, 'banned turn inside': 1}

## A* against Dijkstra

- routes found: 500; no route: 0
- cost mismatches: 0 (largest difference 0.000000 s)
- paths breaking a turn ban, one-way, U-turn or access rule: 0

## Calculation time

- A*, one route: 50 ms median, 125 ms at the 95th percentile
- Dijkstra, one route: 87 ms median, 166 ms at the 95th percentile
- full answer (route, turns, alternatives): 282 ms median, 602 ms at the 95th percentile
- alternatives offered: none 28, one 68, two 404

## Speed source, share of route length

| source | share |
|---|---|
| a recent bus | 10.9% |
| b usual bus | 0.0% |
| c road-type median | 79.9% |
| d assumption | 9.2% |

## One segment closed in the middle of each route

- new route found: 500; no legal route: 0
- answers that used the closed segment: 0
