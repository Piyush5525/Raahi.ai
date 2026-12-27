# Routing scenarios (FICTIONAL roads, SIMULATED)

Expected results were written before the engine.

| scenario | expected | actual | same |
|---|---|---|---|
| normal trip | route=direct, metres=1500, eta_s=150, version=1 | route=direct, metres=1500, eta_s=150, version=1 | yes |
| closure ahead | route=north, version=2, uses_closed=False | route=north, version=2, uses_closed=False | yes |
| closure behind | route=direct, version=1 | route=direct, version=1 | yes |
| closure on the opposite side | route=direct, version=1 | route=direct, version=1 | yes |
| flyover closed, road below open | route=direct via ground, version=2, uses_closed=False | route=direct via ground, version=2, uses_closed=False | yes |
| road below closed, flyover open | route=direct via flyover, version=2, uses_closed=False | route=direct via flyover, version=2, uses_closed=False | yes |
| unverified report | route=direct, version=1, warned=True | route=direct, version=1, warned=True | yes |
| partial, slower way still faster | route=direct, version=1, warned=True | route=direct, version=1, warned=True | yes |
| partial, detour saves under 3 min | route=direct, version=1 | route=direct, version=1 | yes |
| partial, detour saves over 3 min, first update | route=direct, version=1 | route=direct, version=1 | yes |
| partial, detour saves over 3 min, second update | route=north, version=2 | route=north, version=2 | yes |
| new trip while partial | route=north, version=1 | route=north, version=1 | yes |
| no legal route | route=none, says_no_route=True, version=2, uses_closed=False | route=none, says_no_route=True, version=2, uses_closed=False | yes |
| closure on the road being driven | route=none, says_no_route=True, version=2 | route=none, says_no_route=True, version=2 | yes |
| reopening, saving under 3 min | route=north, version=2, new_trip_route=direct | route=north, version=2, new_trip_route=direct | yes |
| reopening after no route | route=direct, version=3 | route=direct, version=3 | yes |
| old update arrives late | route=north, version=2, uses_closed=False, late_accepted=False | route=north, version=2, uses_closed=False, late_accepted=False | yes |
| duplicate closure | route=north, version=2, uses_closed=False | route=north, version=2, uses_closed=False | yes |
| destination outside the area | route=none, says_not_supported=True | route=none, says_not_supported=True | yes |
| GPS lost, then closure | route=none, version=2 | route=none, version=2 | yes |
| GPS back after closure | route=north, version=3, uses_closed=False | route=north, version=3, uses_closed=False | yes |
| banned turn | route=north, version=1 | route=north, version=1 | yes |
| one-way loop against you | route=none, says_no_route=True, version=2 | route=none, says_no_route=True, version=2 | yes |
