# How reports and routes work

The routing and report part of the server, first built for Delhi and now used for Gurugram too. The whole server is in [V1_ARCHITECTURE.md](V1_ARCHITECTURE.md).

```
 bus recorder ──> backend/data/delhi_bus ──> system4.py update ──> bus speed tables ─┐
 OpenStreetMap ─> road graph, turn restrictions, hospitals ──────────────────┤
                                                                             v
 driver app ──reports──> api_service ──> System 5 incidents ──> road board ──> routing engine
 camera (System 2) ─────>     ^                                                    │
 operator ──decisions─────────┘                                                    v
 driver app <──── trip state over HTTP and WebSocket ───────────────────────── active trip
```

| part | files | job |
|---|---|---|
| road map and speeds | `route_map.py`, `system4.py`, `eta_*.py` | directed road segments, banned turns, one speed per segment |
| routing | `route_engine.py` | A*, ETA range, active trip, reroute, detour offer |
| incidents | `reports.py`, `incidents.py` | merge reports, keep decisions; only an operator or authority verifies |
| rules | `api_service.py` | roles, road state, conflicts, trips, track deletion |
| web server | `api_app.py`, `api_run.py` | endpoints, limits, headers, static files |
| storage | `api_store.py` | SQLite; see [storage.md](storage.md) for the PostgreSQL plan |
| screens | `frontend/apps/apps/dashboard/src/traffic`, `.../driver` | road reports, gates, driving |

## How a closure reaches the driver

1. A report is stored and System 5 builds an incident from all stored events. It only warns.
2. An operator or authority closes it, naming the incident version they were looking at. An older version is refused.
3. The road board is replaced from the incidents, so nothing stale can stay on it.
4. Each active trip is checked. If its route uses the road, a new legal route is made or "no legal route" is said.
5. The screen ignores any state older than the one shown. It says "route changed" only after the map has drawn it.

## Rules that never bend

- A verified closure or a banned turn is never used, in that direction. Only "reopen" lifts a closure.
- A mapped gate is not treated as open: private ones only for trips that start or end inside, others avoided when
  that costs at most 3 minutes (ASSUMPTION), and a locked gate (map tag or operator mark) is never passed unless an
  operator marks it open, with a reason and an audit record. A trip that could only get through one is told
  "no confirmed route: locked gate", shown the gate, and the operator is alerted.
- A vehicle moving against its route, over several positions, gets a route for the way it is really going, or none.
- Unverified reports never reroute.
- Missing data never means a road is open.
- ETAs are estimates, not validated for ambulances.

## After a restart

Events and gate marks are replayed, saved trips are reloaded, and every route is checked against closures and gates
before the server answers. Alert ids are unchanged, so screens do not speak them again.

## Not connected

The System 3 collision experiment is not imported by anything (a test checks this). System 2 camera results can be
posted as camera reports, but no live camera runs in the demo.
