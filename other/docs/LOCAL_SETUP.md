# Local setup on Windows

You need Python 3.12, Node 24, Git and Docker Desktop (running). Open PowerShell in the main project folder.

## Every day

```powershell
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend
```

Then open http://127.0.0.1:8000/ . All six roles sign in there. Ctrl+C stops the server.

It starts empty, because nothing is made up. To see a transfer: sign in as `dispatcher` and register an ambulance for `driver` (page "Ambulances"); as `receiver` say what the hospital can take;
as `driver` switch on "GPS tracking"; then send a patient as `sender`. Use a different browser window for each. Do not type real patient names.

 The passwords are in `backend\.env`, in the lines that start with `RAAHI_DEMO_PASSWORD_`.

## First time on a new computer

1. Copy `frontend\apps\.env.example` to `frontend\apps\.env` and put your public Mapbox key (`pk.`) there. Without it the map is flat. After a change run `build` again.
   Copy `backend\.env.example` to `backend\.env` and fill in the keys. Leave the database and Redis passwords empty: `services` makes them.
2. Put the four hospital files in `backend\data\hospitals\`. They are not in Git.
3. Run, in this order: `install`, `services`, `map`, `services` again, `build`, `backend`.

`map` fetches about 56 MB from OpenStreetMap, for Gurugram only.

## All commands

| command | work |
|---|---|
| `install` | Python and npm packages |
| `services` | database, cache, router, tables, hospital data |
| `map` | road map, once |
| `build` | the screens |
| `backend` | the server. Another port: `backend -Port 8010` (the Google map then does not work) |
| `demo` | the same with made-up patients and ambulances, in a database of its own |
| `frontend` | the screens while you change them, http://localhost:5173/ . Needs `RAAHI_FRONTEND_ORIGINS=http://localhost:5173` in `backend\.env` |
| `health` | what is running |
| `verify` | what works. Asks a paid service only if you approved it |
| `peak` | what Google, Mapbox and Mappls answer now for all hospitals and main roads; about 55 requests, 3 minutes. Stores nothing. Asks nothing in zero-cost mode |
| `phone` | connects an Android phone on the USB cable to this server (`PHONE_TESTING_GUIDE.md`) |
| `report` | hospital data reports in `backend\results\v1` |
| `simulator` | only made-up drives, cut off from everything real, http://127.0.0.1:8100/ |
| `test` | all tests without a browser |
| `browser` | the screens in Microsoft Edge: roles, a whole transfer, drives, simulation, phone to desk |
| `stop` | stops the Docker services; the data stays |

## Keys

| Key | File |
|---|---|
| `Google_Routes_API`, `VITE_GOOGLE_MAPS_API_KEY`, `Mappls_MapmyIndia`, `cesium_ion`, `MAPBOX_API` | `.env` in the main folder |
| `RAAHI_MAPBOX_TOKEN` (public, `pk.`) | `frontend\apps\.env` |
| passwords, database | `backend\.env` |

Never put these files in Git. **In zero-cost mode, which is on by itself, no key is used** (`ZERO_COST_AUDIT.md`).

## Back up the database

```powershell
docker exec raahi-v1-db-1 sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -f /tmp/raahi.dump "$POSTGRES_DB"'
docker cp raahi-v1-db-1:/tmp/raahi.dump data\backups\raahi.dump
```

## If something fails

| message | do this |
|---|---|
| Docker is not running | start Docker Desktop, wait a minute, run `services` |
| Port is in use | the server may be running already; or use another port |
| "the V1 database is not running" | run `services` |
| No route preview | run `map`, then `services` |
| The 3D map is slow or the page closes | the computer draws it without a graphics chip; use the 2D map |
| Docker says no space | drive C: is nearly full. Free some space there |

Never run `docker compose down -v`: it deletes the database.

Windows app: `DESKTOP_APP_STATUS.md`. Phone: `GPS_TRACKING_STATUS.md` and `MOBILE_APP_STATUS.md`.
