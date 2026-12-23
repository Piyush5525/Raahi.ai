"""Routing scenarios on FICTIONAL roads. EXPECTED results were written before the routing engine.

Do not change an expectation to make the engine pass.

The road: a two-way main road A(0,0) - B(500,0) - C(1000,0) - D(1500,0) and a two-way north loop
B - E(500,300) - F(1000,300) - C. Every road is 36 km/h (10 m/s). An ambulance goes from A to D.
"direct" = A B C D (1500 m). "north" = A B E F C D (2100 m).
"""
EXPECTED = {
    "normal trip": {"route": "direct", "metres": 1500, "eta_s": 150, "version": 1},
    "closure ahead": {"route": "north", "version": 2, "uses_closed": False},
    "closure behind": {"route": "direct", "version": 1},
    "closure on the opposite side": {"route": "direct", "version": 1},
    "flyover closed, road below open": {"route": "direct via ground", "version": 2, "uses_closed": False},
    "road below closed, flyover open": {"route": "direct via flyover", "version": 2, "uses_closed": False},
    "unverified report": {"route": "direct", "version": 1, "warned": True},
    "partial, slower way still faster": {"route": "direct", "version": 1, "warned": True},
    "partial, detour saves under 3 min": {"route": "direct", "version": 1},
    "partial, detour saves over 3 min, first update": {"route": "direct", "version": 1},
    "partial, detour saves over 3 min, second update": {"route": "north", "version": 2},
    "new trip while partial": {"route": "north", "version": 1},
    "no legal route": {"route": None, "says_no_route": True, "version": 2, "uses_closed": False},
    "closure on the road being driven": {"route": None, "says_no_route": True, "version": 2},
    "reopening, saving under 3 min": {"route": "north", "version": 2, "new_trip_route": "direct"},
    "reopening after no route": {"route": "direct", "version": 3},
    "old update arrives late": {"route": "north", "version": 2, "uses_closed": False, "late_accepted": False},
    "duplicate closure": {"route": "north", "version": 2, "uses_closed": False},
    "destination outside the area": {"route": None, "says_not_supported": True},
    "GPS lost, then closure": {"route": None, "version": 2},
    "GPS back after closure": {"route": "north", "version": 3, "uses_closed": False},
    "banned turn": {"route": "north", "version": 1},
    "one-way loop against you": {"route": None, "says_no_route": True, "version": 2},
}
