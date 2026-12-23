# Master build progress

Resume from here. Branch: `master-build` (never push or merge). Started 23 Dec 2026.

## Starting state (M0)
- `master` at 4e8197c (System 4 committed). Disk: 96 GB free on E:.
- Python 3.12.10 (.venv), Node 24.19.0, npm 11.17.0. No `docs/` folder, so no PDFs were read.
- Bus recorder: stopped (its status says Ctrl+C, last good poll 03:37 UTC). Not restarted: the rules say not to.
- Uncommitted at start: two System 4 fixes (links under 50 m, standing buses) and the routing engine.

## Status
| milestone | status | loops |
|---|---|---|
| M0 health check | PASSED | 1 |
| M1 routing engine | PASSED | 3 (turn restrictions, gate warning, review fixes) |
| M2 backend | PASSED | 2 (review found 6 bugs) |
| M3 operator dashboard | not started | |
| M4 driver web app | not started | |
| M5 end-to-end | not started | |
| M6 hardening | not started | |
| M7 final check | not started | |

## M0 plan and checks
Plan: record the state, make the branch, run all tests.
- [x] all tests pass (203)  - [x] disk >= 25 GB  - [x] versions recorded  - [x] System 4 work committed

## M1 plan and checks
Plan: check the routing engine against the routing prompt, review the diff, fix, commit on `master-build`.
- [x] A* equals Dijkstra on 500 trips  - [x] scripted closure cases, reroute, reopening
- [x] speed-source labels  - [x] HTML demo, looked at in a browser  - [x] review clean, full suite passes (203 passed)

## Bugs found on review
1. (M1) Two closures on one road: one behind the ambulance could hide one ahead. Unsafe. Fixed, test added.
2. (M1) Alternatives crashed (KeyError) when the current road was closed behind. Fixed, test added.
3. (M1) A route using one segment twice moved the ambulance backwards. Fixed, test added.
4. (M1) A trip starting at its destination crashed on the first move. Fixed, test added.
5. (M1) Turns folded inside one map segment were not enforced. Fixed, test added.

6. (M2) After GPS loss the new route started from the old position. Unsafe. Fixed, test added.
7. (M2) A report could name a road far from itself, which an operator might then close. Fixed, test added.
8. (M2) A trip starting at its destination raised "no route". Fixed, test added.
9. (M2) Two decisions in the same instant: the earlier won. Fixed, test added.
10. (M2) An event stream stayed open after the login expired. Fixed, test added.

## Carried into M2
- A System 5 incident's id can change when an older report joins it, which would leave the old closure stuck
  on the routing board. The backend must replace the whole incident set, not add to it.
- Bus speeds are fixed when the engine is made; a running server must refresh them.

## M2 plan and checks
Plan: `api_store.py` (SQLite event store behind a small interface), `api_service.py` (all rules), `api_app.py`
(FastAPI on 127.0.0.1). Incidents stay computed by System 5 from stored events; the routing board is replaced from
them after every change. Optional detours are offered, not applied. Tests use a fictional map.
Pass when `tests/test_api.py` passes, the full suite passes, the server runs on the real map and answers a full
trip + report + closure over HTTP and WebSocket, and a review finds nothing serious.
- [x] tests written first  - [x] endpoints  - [x] roles, hashing, audit, conflicts  - [x] track deletion
- [x] Systems 2 and 5 and routing connected  - [x] reconnect without repeated alerts  - [x] storage plan written
- [x] live run on the real map over HTTP and WebSocket  - [x] full suite 239 passed

## Carried into M6
- Login lock-out is by name, so anyone local can lock a name for a minute; failure list is not pruned.
- A vehicle driving the wrong way within 40 m of its route is not noticed.
