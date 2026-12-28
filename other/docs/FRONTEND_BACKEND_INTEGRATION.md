# The new screens on the real server

28 December 2026. For anybody who runs or changes RAAHI.

One address, one sign-in: **http://127.0.0.1:8000/**. The server gives out the pages itself, so there is no second address to set up. It answers this computer only.

## What each account sees

| Account | Pages |
|---|---|
| `sender`, `sender2` (sending hospital) | Live map, Transfers, Send a patient, Routes and traffic, Overview, Account |
| `receiver` to `receiver5` (receiving hospital) | Live map with accept, decline and preparing; Transfers; What we can take; Routes and traffic; Overview; Account |
| `dispatcher` (ambulance service) | Live map with free ambulances; Transfers; Ambulances; Routes and traffic; Overview; Account |
| `driver` to `driver4` | My job with "GPS tracking", Report incident, Account, Test journeys |
| `operator`, `operator2` | Road reports, Report a problem, Routes and traffic with the entrance checks, Activity log, Overview, Account |
| `authority` | Emergencies, Road reports, Report a problem, Routes and traffic, Overview, Account |

Every "Account" page also leads to "Where the data comes from", with the state of each provider.

The menu is for comfort. The server checks the role again at every request. The authority can also decide on road reports: that was so before, and it stays.

## How the parts fit

```
browser  --  /            new screens   frontend/apps/apps/dashboard/dist
         --  /classic/ /drive/ /ops/    older screens, kept
         --  /gurugram/                 hospital access checks, 2D and 3D, kept
         --  /api  /trips /incidents /v1 and two WebSockets
                    |
              backend/src/api_run.py --city gurugram
                    |-- api_service, workflow      rules and roles (unchanged)
                    |-- city_map.py                Gurugram roads for the route engine
                    |-- ways.py, ways_api.py       own ways, and ways of Google and Mapbox (v1/plan.py)
                    |-- live_api.py                ambulances, places of phones, what hospitals can take, overview
                    |-- PostgreSQL with PostGIS    transfers, people's checks, hospitals
                    |-- Redis                      short memory and our own request limits
```

- `packages/shared/src/backend.ts` is the only file with server addresses. See `API_COMPATIBILITY.md`.
- The map: our own OpenStreetMap roads first. Google and Mapbox only when the owner approved them (`ZERO_COST_AUDIT.md`), and a 3D view; chosen in one menu and remembered. If one cannot be used, the page says why and shows our own map. Each provider's ways and traffic stay on its own map.
- The driver always gets the flat map. Mapbox needs an extra licence for use in vehicles (`MAPBOX_TRAFFIC_REPORT.md`).
- One sign-in also opens `/gurugram/` and `/classic/` in the same tab; `/ops/` and `/drive/` ask once more. It ends when the tab is closed, when the token is 12 hours old or no longer accepted, or with "Sign out".

## Gurugram instead of Delhi

The server starts with Gurugram. Hospitals are H001 Medanta, H002 Fortis, H003 Artemis, H004 Max and H005 Paras, with the same numbers and places in the transfers, the map and the hospital list; a test compares them. Nothing else is filled in: ambulances, beds and transfers come from people who use RAAHI. Live operation keeps them in PostgreSQL. The old file `backend/data/app/gurugram.db` holds the made-up demo and is used only by `dev.ps1 demo`. The Delhi pilot still starts with `--city delhi`; its tests need it.

Speeds are assumptions by kind of road (`backend/config/route.yaml`), not measurements and not legal limits. No bus record is in Gurugram, so none is used.

## Live operation and demo

| | Live (`dev.ps1 backend`) | Demo (`dev.ps1 demo`) |
|---|---|---|
| Ambulances, patients, beds | only real entries | made up |
| Simulation page | not there; its addresses answer 403 | there, under the violet badge |
| Database | PostgreSQL | a file of its own |

## What the rules do

| On the road ahead | The route |
|---|---|
| Small accident, road open | stays; a warning |
| Report that nobody checked | stays; the operator is asked to check |
| Closure checked by an operator or the authority | that road is left out, in that direction only |
| Heavy traffic, on the Google or Mapbox map | another way is named when it saves enough (`reroute.min_saving_s`); a person decides |
| No open way | said plainly |

One slow road is counted once: when heavy traffic already makes it slow, an accident on it adds nothing.

## Taken out of the menus, kept in the source

Cameras, traffic light control, lanes, vehicle classes, documents, patient names, Google sign-in, codes by text message, and the simulation (demo only).

Where each value comes from: `REAL_DATA_AUDIT.md`.
