# The new screens on the real server

28 December 2026. For anybody who runs or changes RAAHI.

One address, one sign-in: **http://127.0.0.1:8000/**. The server gives out the pages itself, so there is no second address to set up. It answers this computer only.

## What each account sees

| Account | Pages |
|---|---|
| `sender`, `sender2` (sending hospital) | Live map, Transfers, Send a patient, Routes and traffic |
| `receiver` to `receiver5` (receiving hospital) | Live map with accept, decline and preparing; Transfers; Routes and traffic |
| `dispatcher` (ambulance service) | Live map with free ambulances; Transfers; Routes and traffic |
| `driver` to `driver4` | My job, Report a problem |
| `operator`, `operator2` | Road reports, Report a problem, Activity log, Routes and traffic |
| `authority` | Emergencies, Road reports, Report a problem, Routes and traffic |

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
                    |-- ways.py, ways_api.py       route comparison and simulation
                    |-- SQLite: transfers   PostGIS: hospitals and access checks
```

- `packages/shared/src/backend.ts` is the only file with server addresses. See `API_COMPATIBILITY.md`.
- The map: Mapbox when it can be used, else a flat map of our own OpenStreetMap roads. The change is automatic when the key is refused, Mapbox cannot be reached, or the computer cannot draw 3D.
- The driver always gets the flat map. Mapbox needs an extra licence for use in vehicles (`MAPBOX_TRAFFIC_REPORT.md`).
- One sign-in also opens `/gurugram/` and `/classic/` in the same tab; `/ops/` and `/drive/` ask once more. It ends when the tab is closed, when the token is 12 hours old or no longer accepted, or with "Sign out".

## Gurugram instead of Delhi

The server starts with Gurugram. Hospitals are H001 Medanta, H002 Fortis, H003 Artemis, H004 Max and H005 Paras, with the same numbers and places in the transfers, the map and the hospital list; a test compares them. Ambulances, drivers, beds and patients are made up. Gurugram transfers have a database of their own (`backend/data/app/gurugram.db`), so nothing from Delhi was changed. The Delhi pilot still starts with `--city delhi`; its tests need it.

Speeds are assumptions by kind of road (`backend/config/route.yaml`), not measurements and not legal limits. No bus record is in Gurugram, so none is used.

## Three things that are never mixed

| Page part | Data | Can it change a real route? |
|---|---|---|
| Routes | our road map, assumed speeds, closures checked by a person | it is the route |
| Traffic | live from Mapbox, to look at | no |
| Simulation | made up, always under the violet badge | no: own engine, no database, no alerts |

## What the rules do

| On the road ahead | The route |
|---|---|
| Small accident, road open | stays; a warning |
| Report that nobody checked | stays; the operator is asked to check |
| Closure checked by an operator or the authority | that road is left out, in that direction only |
| Heavy traffic (simulation) | another way is offered when it saves enough (`reroute.min_saving_s`); a person accepts |
| No open way | said plainly |

One slow road is counted once: when heavy traffic already makes it slow, an accident on it adds nothing.

## Taken out of the menus, kept in the source

Cameras, traffic light control, lanes, vehicle classes, documents, patient names, Google sign-in, codes by text message.
