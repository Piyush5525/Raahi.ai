# V1 audit, Gurugram (28 December 2026)

*Written on 28 December 2026, before the new screens. The files of `frontend/web` that it names were removed on 29 December; `/gurugram/` no longer exists.*

The state of the project before the Gurugram work, and what was done about each point.
Before any change all 1,538 tests passed (394 seconds).

## 1. Working

- Transfer workflow: request, hospital answers, ambulance, arrival, handover, alerts (`backend/src/workflow*.py`, `api_app.py`). One server, seven kinds of sign-in, SQLite.
- Transfer screens (`frontend/web/src/transfer`) and the older driver and control screens.
- Note reader: rules plus an optional AI. Staff check every field.
- Route choice, road reports and re-routing on the Delhi map.
- ML: vehicle counting, video queue, bus travel times. Kept, not part of V1.

## 2. Missing before, now added

Gurugram road data, PostgreSQL with PostGIS, database migrations, Redis, Docker services, a road router, TomTom, Google and Cesium connections, a 3D map, hospital access points, a health page, Windows commands.

Still missing: live ambulance position from a real phone, a route screen with traffic, anything in the flow chart after "evaluate traffic". See the last part of `V1_ARCHITECTURE.md`.

## 3. Experimental

- AI note reader: measured on few made-up notes.
- Bus travel time model, junction model, vehicle counting: tested on small or foreign data (`limits.md`).

## 4. Simulated

These are practice data and must never be shown as live:

| what | where |
|---|---|
| Ambulances, their movement and hospital beds | `backend/config/demo_transfer.yaml`, `demo.yaml` |
| Road reports | `backend/src/reports_sim.py` |
| Traffic on the Delhi demo map | `backend/src/route_demo.py` |
| Alert calls and messages | written to a log only; nothing is sent |

## 5. Places written into the code or settings

| place | where |
|---|---|
| Delhi, AIIMS and its area | `backend/config/pilot.yaml`, `demo.yaml`, `demo_transfer.yaml`, `hospitals.yaml`, `hospitals_checked.yaml` |
| Delhi in code | `backend/src/roads.py`, `route_demo.py`, `load_check.py`, `reports_sim.py`, `api_run.py`, `api_service.py` |
| Map centre and hospital names | `frontend/web/src/shared/MapView.tsx` |

The new part keeps its area in one file: `backend/config/gurugram.yaml`.

## 6. Outside services

| service | state |
|---|---|
| OpenStreetMap (Overpass) | used once to fetch roads |
| Mapillary | used for the junction study only |
| TomTom Flow and Incidents | works; not shown, see `tomtom_terms.md` |
| Google Routes | works; never drawn on our maps |
| Cesium ion | works |
| HERE | off, no key needed |

## 7. Packages V1 does not need

torch, torchvision, ultralytics, opencv, transformers and the video tools. They stay installed for the ML folder. A test checks that the V1 part does not load them. They are not in `backend/requirements-backend.txt`.

## 8. Doubles

- Two sign-in addresses: `/login` and `/api/login`. Both are used by screens, so both stay.
- Two map components: the old `MapView` (Delhi) and the new Gurugram pages.
- Two places for road reports: the old report system (SQLite, working) and the new tables (PostGIS, empty). Join them in the next phase.
- Two hospital lists: Delhi (settings files) and Gurugram (PostGIS).

## 9. Security and settings

| finding | state |
|---|---|
| Keys only in `.env`, which Git ignores | good; checked again before the commit |
| The TomTom key is in both `.env` files | harmless; keep one |
| The Cesium key must reach the browser | given only after sign-in. The owner must check that it is a limited, public key |
| Old sign-in tokens are never deleted from the database | open; they do expire |
| pillow has a known weakness (CVE-2026-137940) without a fix | open; V1 does not open pictures |
| Database, cache and router | reachable from this computer only |
| The GitHub repository is public | hospital files and road data are not in Git |

## 10. Still to move to Gurugram

The transfer workflow, route choice, re-routing, practice ambulances and the old map screens still use Delhi. The new Gurugram map stands beside them at `/gurugram/`.
