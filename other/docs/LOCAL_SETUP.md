# Local setup on Windows

You need Python 3.12, Node 24, Git and Docker Desktop (running). Open PowerShell in the main project folder.

## Every day

```powershell
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend
```

Then open http://127.0.0.1:8000/ . All six roles sign in there. Hospital access checks are at http://127.0.0.1:8000/gurugram/ ,
the older screens at http://127.0.0.1:8000/classic/ . Ctrl+C stops the server.

Sign in as `operator` to check access points, or `sender` to look only. The passwords are in `backend\.env`, in the lines that start with `RAAHI_DEMO_PASSWORD_`.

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
| `backend` | the server. Another port: `backend -Port 8010` |
| `frontend` | the screens while you change them, http://localhost:5173/ . Needs `RAAHI_FRONTEND_ORIGINS=http://localhost:5173` in `backend\.env` |
| `health` | what is running |
| `verify` | a few live requests to TomTom, Google and Cesium |
| `report` | hospital data reports in `backend\results\v1` |
| `test` | all tests |
| `stop` | stops the Docker services; the data stays |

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
