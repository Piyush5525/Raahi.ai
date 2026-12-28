# Dependency status (28 December 2026)

What the words mean. **Working**: used and tested here. **Live verified**: a real request to the outside service got a good answer. **Configured**: the settings are there. **Installed**: on this computer, not used by V1. **Unconfigured**: no key or setting. **Blocked**: something outside the code stops it. **Future scope**: not in V1.

## Services in Docker (this computer only)

| service | version | state | memory now | size on disk |
|---|---|---|---|---|
| PostgreSQL with PostGIS | 17 / 3.5 (`postgis/postgis:17-3.5-alpine`) | Working, healthy | 100 MB | 729 MB |
| Redis | 8.4 (`redis:8.4-alpine`) | Working, healthy | 9 MB | 142 MB |
| OSRM | 6.0.0 | Working | 89 MB | 100 MB |

13 tables, 8 map indexes; the tables match the code (`alembic check`).

## Outside services

| service | state | what was seen |
|---|---|---|
| TomTom Traffic Flow | Live verified; use **Blocked** by its terms | 6 of 6 test points in Gurugram answered with speed, normal speed, travel time, confidence and a road-closed sign |
| TomTom Incidents | Live verified; use **Blocked** by its terms | 42, then 46 in the area: 40 closures, 5 road works, 1 jam. All had a place and a start time, almost none an end time or a delay |
| Google Routes | Live verified | one test: 4,479 m, 584 s with traffic. Never drawn on our maps |
| Cesium ion (ground and buildings) | Live verified | rights of the key could not be read |
| OpenStreetMap Overpass | Live verified | roads fetched once |
| HERE | Unconfigured, off | not needed |
| Position from a phone | Configured | no device connected |

The TomTom test was made at about 5 in the morning, when roads are empty: speed was the same as normal speed everywhere. **That it shows jams in Gurugram is not proven yet.** Repeat `dev.ps1 verify` between 6 and 8 in the evening.

An empty incident list does not mean that the roads are clear.

## Python (3.12.10)

| package | version | state |
|---|---|---|
| fastapi / uvicorn | 0.168.4 / 0.58.0 | Working |
| pydantic / pydantic-settings | 2.14.4 / 2.16.4 | Working |
| SQLAlchemy / GeoAlchemy2 / alembic | 2.1.10 / 0.21.0 / 1.20.1 | Working |
| psycopg | 3.3.11 | Working |
| redis / httpx | 8.2.1 / 0.29.0 | Working |
| osmnx / networkx / shapely | 2.2.0 / 3.7 / 2.2.0 | Working |
| pytest | 9.2.0 | Working |
| polyline, pytest-asyncio, websockets, pyproj, geopandas | 2.0.5 / 1.5.0 / 17.4 / 3.8.0 / 1.2.1 | Installed; the V1 code does not call them itself |
| torch, ultralytics, opencv, transformers | | Installed for the ML folder; V1 does not load them |

`pip check` finds no conflict.

## Screens (Node 24.19.0)

| package | version | state |
|---|---|---|
| react / vite / typescript | 19.3.1 / 8.4.5 / 7.1.2 | Working |
| maplibre-gl | 6.23.1 | Working |
| cesium | 1.148.1 | Working |
| @turf/turf | 7.5.1 | Working |

`npm audit` finds no known weakness.

## Map data

44,364 road parts, 14,079 km, 69,370 junctions, 5,708 one-way roads; 99.0% of the junctions can reach each other. Missing in the source: speed limit on 98%, lanes on 97%, name on 95%. Full list: `backend/results/v1/roads_report.md`.

## Future scope

Cameras, YOLO, ByteTrack, OpenCV, traffic lights, green corridor, model training, GPU. Nothing was installed for these.
