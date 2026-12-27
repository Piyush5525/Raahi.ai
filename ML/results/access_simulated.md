# System 2 on SIMULATED scenarios (not real accuracy)

## Original 13 scenarios

| scenario | expected | actual | ambulance expected / actual | match | reason |
|---|---|---|---|---|---|
| free_flow | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| heavy_slow | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| red_light_queue | uncertain | uncertain | unknown / unknown | yes | stopped vehicles on a red signal |
| queue_unknown_signal | uncertain | uncertain | unknown / unknown | yes | stopped queue and signal unknown |
| one_zone_blocked | partial | partial | likely / likely | yes | obstruction in zone2; car-or-larger exits in zone1, zone3 |
| all_blocked_green | suspected_closed | suspected_closed | unlikely / unlikely | yes | possible closure or severe jam - operator check needed |
| only_bikes | uncertain | uncertain | unknown / unknown | yes | no recent car-or-larger exit |
| empty_road | uncertain | uncertain | unknown / unknown | yes | no traffic |
| frozen_camera | uncertain (via open) | uncertain | unknown / unknown | yes | bad camera: frozen |
| parked_at_edge | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| blockage_clears | open (via partial) | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |
| opposite_north | uncertain | uncertain | unknown / unknown | yes | no recent car-or-larger exit |
| opposite_south | open | open | likely / likely | yes | car-or-larger exits in zone1, zone2; no lasting obstruction |

13 of 13 match.

## New cases

| scenario | expected | actual | ambulance expected / actual | match | reason |
|---|---|---|---|---|---|
| free_left_beside_red | uncertain | uncertain | unknown / unknown | yes | queue in zone2, zone3 beside moving traffic, signal unknown: could be a red light |
| parked_in_unused_zone | open | open | likely / likely | yes | car-or-larger exits in zone1, zone3; no lasting obstruction; note: parked vehicle in zone2, no moving traffic there |
| queue_past_entry_on_green | suspected_closed | suspected_closed | unlikely / unlikely | yes | possible closure or severe jam - operator check needed |
| long_gridlock_on_green | suspected_closed | suspected_closed | unlikely / unlikely | yes | possible closure or severe jam - operator check needed |
| blocked_after_traffic | partial | partial | likely / likely | yes | obstruction in zone2; car-or-larger exits in zone1, zone3 |
| clears_after_traffic | open (via partial) | open | likely / likely | yes | car-or-larger exits in zone1, zone2, zone3; no lasting obstruction |

6 of 6 match.
