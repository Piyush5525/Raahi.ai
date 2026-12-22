# System 2 on SIMULATED scenarios (not real accuracy)

| scenario | expected | actual | ambulance expected / actual | match | reason |
|---|---|---|---|---|---|
| free_flow | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| heavy_slow | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| red_light_queue | uncertain | uncertain | unknown / unknown | yes | stopped vehicles on a red signal |
| queue_unknown_signal | uncertain | uncertain | unknown / unknown | yes | stopped queue and signal unknown |
| one_zone_blocked | partial | partial | likely / likely | yes | obstruction in zone2; car-or-larger exits in zone1, zone3 |
| all_blocked_green | suspected_closed | suspected_closed | unlikely / unlikely | yes | every zone obstructed, vehicles arriving, no car-or-larger exit, signal green |
| only_bikes | uncertain | uncertain | unknown / unknown | yes | no recent car-or-larger exit |
| empty_road | uncertain | uncertain | unknown / unknown | yes | no traffic |
| frozen_camera | uncertain (via open) | uncertain | unknown / unknown | yes | bad camera: frozen |
| parked_at_edge | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| blockage_clears | open (via partial) | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| opposite_north | uncertain | uncertain | unknown / unknown | yes | no recent car-or-larger exit |
| opposite_south | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2; no lasting obstruction |

13 of 13 match.

## Weak cases (simulated)

| situation | what is really happening | reported | ambulance |
|---|---|---|---|
| free left turn while others wait at a red light, signal not given | normal red light | partial | likely |
| parked car in a zone that nothing else uses | one parked car | partial | likely |
| road blocked on green, queue already backed past the entry line | road blocked | uncertain | unknown |
| long junction gridlock on green, not a closure | heavy jam | suspected_closed | unlikely |
