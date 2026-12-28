# Our road map: what the 14,079 km are

28 December 2026. For the owner. Data: OpenStreetMap, © OpenStreetMap contributors, ODbL 1.0. Made by `backend/scripts/road_audit.py`; full numbers in `backend/results/v1/road_audit.json`.

**Result:** 14,079 km is not the length of Gurugram's roads. It counts a two-way road twice, once for each direction, in a square that reaches into Delhi and Faridabad. **In the city itself there are about 4,960 km of roads**, each line once. If the two sides of divided roads count as one, it is about 4,415 km.

## Length in km

| | Whole square | Gurugram district | City (Gurugram tehsil) | Area of our route engine |
|---|---|---|---|---|
| Area, km² | 701 | 1,250 | 332 | 245 |
| **Each road once** | **7,844** | **6,874** | **4,961** | **4,317** |
| Once for each direction | 14,061 | 12,288 | 8,829 | 7,644 |
| Tagged as National Highway | 228 | 183 | 123 | 115 |
| Motorway | 158 | 137 | 90 | 88 |
| Trunk | 155 | 114 | 52 | 44 |
| Primary | 104 | 70 | 58 | 50 |
| Secondary | 458 | 399 | 362 | 344 |
| Tertiary | 816 | 672 | 433 | 349 |
| Unclassified | 215 | 170 | 68 | 18 |
| Residential | 4,388 | 3,993 | 2,966 | 2,630 |
| Living street | 54 | 23 | 21 | 18 |
| Service | 1,497 | 1,295 | 911 | 776 |
| Private | 1,147 | 1,075 | 920 | 882 |
| Limited access | 67 | 44 | 44 | 40 |
| Closed to all by its tag | 9 | 8 | 8 | 8 |
| Not for motor vehicles | 6 | 6 | 6 | 6 |
| Drawn twice | 0 | 0 | 0 | 0 |

The district is larger than our square, so its column holds only the part inside the square. Slip roads are inside the class of their main road. Highway, private and limited roads are also counted in their class, so the lines cannot be added up.

**Not in our road map**, because no ambulance can use them (whole square): footways 89 km, paths 28, field tracks 320, cycle ways 15, pedestrian streets 3, steps 3.

## Why it differs from GMDA's 5,670 km

| Reason | Effect |
|---|---|
| Both directions counted | 14,061 instead of 7,844 km |
| The square reaches outside the district | about 970 km |
| The square holds more than the city | 7,844 instead of 4,961 km |
| Two sides of a divided road are two lines | about 545 km in the city |
| Private and service roads | up to 1,800 km in the city; GMDA may leave them out |
| GMDA's own area and classes | not known |

So the two numbers are of the same size once the same thing is counted. That does not prove that either is right. A fair comparison needs GMDA's boundary and its list of classes.

14,079 is the figure of the route graph; the count from the file gives 14,061 (0.1% less, from cutting at the edge).

## Missing

- A surface is written for 992 of 4,961 km in the city. For the rest it is not known.
- Legal speed limits are rare. None was invented; our times rest on assumed speeds.
- Nothing was deleted or changed in the road map.
