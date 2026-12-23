RESULT FOR CHAT - MASTER BUILD
(Raahi.ai, 23 Dec 2026. A local demo for the 5 km around AIIMS, New Delhi. The ambulance is SIMULATED.)

## Milestones

| milestone | status | loops | proof |
|---|---|---|---|
| M0 health check | PASSED | 1 | 203 tests passed; System 4 work committed; 96 GB free |
| M1 routing engine | PASSED | 3 | A* equals Dijkstra on 500 trips, 0 mismatches; closing a road on each route: 500 rerouted, 0 used it |
| M2 backend | PASSED | 2 | API tests, and a live run over HTTP and WebSocket on the real map |
| M3 operator dashboard | PASSED | 3 | browser scenarios and screenshots |
| M4 driver web app | PASSED | 3 | browser scenarios and screenshots |
| M5 end-to-end | PASSED | 1, repeated after M7 | 23 scenarios, 3 runs in a row on the final code: 23, 23, 23 |
| M6 hardening | PASSED | 2 | see below |
| M7 final check | PASSED | 3 | fresh clone, README only: setup, demo script walked in Edge, both test commands |

## Start the demo (this computer, already set up)

1. In the project folder: `.\.venv\Scripts\python.exe start.py`
2. Open `http://127.0.0.1:8000/drive/` (narrow window) and `http://127.0.0.1:8000/ops/` (wide window).
3. Sign in as `driver` and `operator` with the passwords in `.env` (`RAAHI_DEMO_PASSWORD_...`), then follow
   `docs/demo_script.md`.

A new computer needs the one-time setup in `README.md`.

## Tests

- `pytest`: **247 passed, 0 failed** (in the fresh clone).
- `pytest e2e`: **23 passed, 0 failed**, three times in a row. These are your 15 scenarios plus 8 from my own review.
- One failure worth knowing: the first browser run on the fresh clone failed in scenario 11. See "For your approval", 2.
- M6: npm audit found 0 vulnerabilities. pip-audit leaves one: Pillow 13.0.0 (CVE-2026-137940), no fixed version listed;
  the server never opens uploaded images. No `.env` value and no key-shaped string in git history.
- 20 simulated trips at once: position updates 84 ms median, 1.8 s worst; publishing a closure 1.9 s; all 20 trips
  got it; 0 errors (`results/app/load_report.md`).

## Five most important bugs found and fixed

1. A closure behind the ambulance could hide a closure ahead on the same road, so the route went through it.
2. After GPS loss, the new route started from the old position.
3. The app could speak a turn of a new route before the map showed it and before "route changed".
4. An unverified report saying "passable" showed a green "Open" badge on the dashboard.
5. Closing a road with 20 trips running froze the server for 7.7 s. It is now 1.9 s.

The full list is in `PROGRESS.md`.

## For your approval

1. **Gates.** Routes may pass a mapped gate, with a warning. 243 of 500 test routes do. A locked gate would stop an
   ambulance. Do you want gates allowed, or blocked?
2. **A test I changed.** Scenario 11 cut the connection before the map had downloaded and then asked for a screenshot of
   the map. It now waits for the map first. No expected result changed.
3. **Another test change.** The WebSocket API test now skips the new heartbeat messages. No expected result changed.
4. **Hindi.** Text and voice need a fluent speaker. The app says so on the preferences screen.
5. **Merging.** Everything is on `master-build`. `master` is unchanged. Nothing was pushed or deployed.

## Other decisions I made (all in DECISIONS.md)

- No U-turns except at dead ends, so a closure on the road being driven can give "no legal route".
- Starting a new trip ends the same driver's earlier one and deletes its location track.
- The dashboard says "Open" only after an operator said so.
- With no bus recording at all, the demo still starts and labels every speed an assumption.
- Installed only in the project: FastAPI, uvicorn, httpx, Playwright, pip-audit, the web packages. `setuptools` was
  upgraded. The browser tests use the installed Microsoft Edge.
- Demo passwords were added to `.env`; no other line there was changed.

## Known limits

- **Travel times are not validated for ambulances.** They come from bus speeds. In the benchmark, 79.9% of route length
  used road-type medians, 10.9% a recent bus and 9.2% an assumption.
- The bus recording is short and old, so a demo run now has no "recent bus" speeds.
- The bus recorder was already stopped (last good poll 03:37 UTC). I did not restart it.
- No signal delays. A vehicle going the wrong way within 40 m of its route is not noticed.
- One computer, `127.0.0.1` only, no HTTPS. Active trips do not survive a restart.
- Login lock-out is by name, so anyone on this computer can lock a name for a minute.
- Tested only in Edge, at phone and desktop widths. No screen reader was run. No driver or operator has tried it.
- No live camera is connected, and the collision model from System 3 is not used.

## Real, simulated, assumed

- **Real:** road map, turn restrictions and hospital names (OpenStreetMap); recorded bus positions (Delhi Transport
  Stack).
- **Simulated:** the ambulance, every report and decision, the 20-trip load.
- **Assumed:** speeds where there is no data, the slow factor for partly blocked roads, thresholds in `config/`.

## Screenshots to look at first (`results/e2e/`)

1. `03_driver_rerouted.png`: the new route after the closure.
2. `03_ops_confirm.png`: what the operator confirms before publishing.
3. `03_ops_closed.png`: the closed road on the dashboard.
4. `07_no_route.png`: what the driver sees when there is no legal route.
5. `06_offer_accept.png`: the optional detour.
6. `16_navigation_hindi_night.png`: Hindi, night mode.
