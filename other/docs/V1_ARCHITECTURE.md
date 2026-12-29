# V1 architecture, Gurugram

One server, one sign-in, one web app. No address of the API was changed when the older screens were removed on 29 December 2026.

```
browser
  /             all six roles: 3D city (three.js), or Google, Mapbox, MapLibre, Cesium
      |
FastAPI server, 127.0.0.1:8000   (backend/src/api_run.py)
  /api/...      transfer workflow   -> SQLite
  /v1/...       Gurugram part       -> backend/src/v1
      |-- PostgreSQL 17 + PostGIS 3.5   hospitals, access points, roads, reports, positions
      |-- Redis 8                       request limits, short-lived answers
      |-- OSRM 6                        route previews on our own OpenStreetMap roads
      |-- TomTom, Google, Cesium        only through backend/src/v1/providers
```

## Files

| file | work |
|---|---|
| `backend/config/gurugram.yaml` | area, limits, how often |
| `v1/settings.py` | reads `.env`; hides keys |
| `v1/models.py`, `backend/migrations` | 13 tables |
| `v1/hospitals.py` | import, reading, checking an access point |
| `v1/preview.py`, `providers/osrm.py` | route preview |
| `v1/providers/tomtom.py` | traffic flow and incidents, two separate services |
| `v1/providers/google.py`, `cesium.py` | route time check, 3D map |
| `v1/tracking.py` | position input, ready for a phone; none connected |
| `v1/roads.py` | fetches and checks the road map |
| `v1/quality.py`, `verify.py` | reports and live checks |

## Rules built in

- A campus point is never an entrance. Entry gate, exit gate, drop-off and approach road are separate and start as "not known".
- Checking an access point needs an operator, a source and a date. Even then `routing_enabled` stays false. A person must decide that in a later phase.
- A door for people on foot can never be a vehicle destination. The database refuses it.
- Every preview says that it is a prototype and gives no arrival time.
- Old traffic answers are marked as old. No answer means "unknown", never "clear road".
- If an outside service fails, its part says so and the rest works.
- TomTom data is not shown, stored or used for a route until TomTom agrees in writing.
- Google content is never drawn on MapLibre or Cesium.
- Google and TomTom times are never added together.

## The flow chart: what exists

| step | state |
|---|---|
| Select sending and receiving hospital | works, five hospitals |
| Ambulance position | works from the browser of the driver, after consent; no fixed device in a vehicle |
| Candidate routes | works as a preview between campus points |
| Evaluate traffic and incidents | TomTom answers; use waits for its permission |
| Road condition: normal, heavy, closure, small incident | works; colours only with live speeds that may be used, else "No live traffic" |
| Recommend a faster route, person confirms the change | works in practice drives and in the simulator, with made-up traffic |
| Live monitoring, arrival, complete transfer | works with the real place of the driver's device |

Not in V1: cameras, computer vision, traffic lights, green corridor, model training, GPU.
