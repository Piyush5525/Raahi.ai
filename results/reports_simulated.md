# System 5 on SIMULATED reports (not real accuracy)

200 fictional reports, seed 7. Known incidents include 8 close pairs (30-300 m apart), 5 flyover / road-below pairs and 5 opposite-direction pairs.
Made-up noise: 60% of reports name the road, 20% do not know the direction, 80% give the type accident, delays up to 45 minutes.

| GPS noise (m) | true incidents | found | wrong-merge pairs | mixed incidents | missed-merge pairs | of those linked as possible | split incidents |
|---|---|---|---|---|---|---|---|
| 10 | 76 | 114 | 1 | 1 | 147 of 323 | 147 | 23 |
| 30 | 76 | 119 | 8 | 3 | 170 of 323 | 143 | 26 |
| 60 | 76 | 147 | 14 | 4 | 242 of 323 | 73 | 37 |

## Why merges were missed (GPS noise 30 m)

| first reason that applies | pairs |
|---|---|
| a direction is unknown | 142 |
| a road is unknown | 16 |
| over the distance limit (GPS noise) | 8 |
| other (distance to the first report) | 4 |

## Wrong merges by the kind of incident (GPS noise 30 m)

| kind | pairs |
|---|---|
| close pair | 7 |
| flyover pair | 1 |

Over 20 other seeds (GPS 30 m), wrong-merge pairs: median 12, range 0-29.
Over 20 other seeds (GPS 30 m), missed-merge pairs: median 135, range 94-170.

## Operator cards (possible matches shown together, nothing merged)

| GPS noise (m) | true events | incidents | cards | cards mixing events | events on more than one card |
|---|---|---|---|---|---|
| 10 | 76 | 114 | 74 | 5 | 3 |
| 30 | 76 | 119 | 79 | 8 | 11 |
| 60 | 76 | 147 | 116 | 9 | 33 |

Over 20 other seeds (GPS 30 m), cards: median 78, range 72-82.
Over 20 other seeds (GPS 30 m), cards mixing events: median 9, range 5-11.
