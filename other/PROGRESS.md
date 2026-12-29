# Master build progress

Resume from here. Branch: `master-build` (never push or merge). Started 23 Dec 2026.

## Starting state (M0)
- `master` at 4e8197c (System 4 committed). Disk: 96 GB free on E:.
- Python 3.12.10 (.venv), Node 24.19.0, npm 11.17.0. No `other/docs/` folder, so no PDFs were read.
- Bus recorder: stopped (its status says Ctrl+C, last good poll 03:37 UTC). Not restarted: the rules say not to.
- Uncommitted at start: two System 4 fixes (links under 50 m, standing buses) and the routing engine.

## Status
| milestone | status | loops |
|---|---|---|
| M0 health check | PASSED | 1 |
| M1 routing engine | PASSED | 3 (turn restrictions, gate warning, review fixes) |
| M2 backend | PASSED | 2 (review found 6 bugs) |
| M3 operator dashboard | PASSED | 3 (layout, review fixes) |
| M4 driver web app | PASSED | 3 (same loops as M3) |
| M5 end-to-end | PASSED | 1 (3 runs in a row, 21 of 21 each) |
| M6 hardening | PASSED | 2 (slow closure found and fixed) |
| M7 final check | PASSED | 3 (busy map server, flaky scenario; no-bus-data fixed beforehand) |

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
Pass when `backend/tests/test_api.py` passes, the full suite passes, the server runs on the real map and answers a full
trip + report + closure over HTTP and WebSocket, and a review finds nothing serious.
- [x] tests written first  - [x] endpoints  - [x] roles, hashing, audit, conflicts  - [x] track deletion
- [x] Systems 2 and 5 and routing connected  - [x] reconnect without repeated alerts  - [x] storage plan written
- [x] live run on the real map over HTTP and WebSocket  - [x] full suite 239 passed

11. (M4) A turn of the new route could be spoken before "route changed" and before the map showed it. Fixed, test added.
12. (M3) An unverified report saying "passable" showed a green "Open" badge. Fixed, test added.
13. (M3) Six action buttons were clipped and unreadable. Fixed, layout check added.
14. (M4) End trip and Report were below the fold while driving. Fixed, check added.
15. (M4) A trip lost by the server left its old route on screen. Fixed, test added.
16. (M2) A driver's earlier trips stayed active and kept their tracks. Fixed, test added.
17. (M4) Lost connection and lost GPS were only shown, not spoken. Fixed (GPS speech has no test of its own).
18. (M4) Reloading on the preview screen started the simulated drive. Fixed, test added.
19. (M3) A slow old poll answer could replace a newer one. Fixed by review; no test.

20. (M6) Closing a road with 20 trips running blocked the server for 7.7 s; every position update also woke every
    event stream. Now 1.9 s. Test added for the stream part; `backend/src/load_check.py` measures the whole.
21. (M6) A binary WebSocket message raised an unhandled error. Fixed, test added.

## Carried into M6
- Login lock-out is by name, so anyone local can lock a name for a minute; failure list is not pruned.
- A vehicle driving the wrong way within 40 m of its route is not noticed.

## M3 + M4 plan and checks
Plan: one Vite + React + TypeScript project in `frontend/web/` with pages `/ops/` and `/drive/`, served by the backend.
Browser tests in `frontend/e2e/` (real Edge, real pilot map, fresh database per scenario) are the pass checks for both,
with screenshots that are looked at. Server gets: state `revision`, closed-road shapes, WebSocket heartbeat.
- [x] dashboard: queue, map, evidence, tabs when narrow, confirm before publishing, all states
- [x] driver: home/search, preview, navigation, report, complete, preferences; English + Hindi (to be reviewed)
- [x] day and night, 48 px targets, 16 px text, keyboard, screen-reader labels, reduced motion

## M5 plan and checks
Plan: `start.py` is the one command (builds the screens if needed, serves on 127.0.0.1). The 15 scenarios, plus the
extra ones from review, run in Edge against the real pilot map. Run the whole set 3 times in a row.
- [x] one command starts everything (checked: every demo account signs in, both screens load, 127.0.0.1 only)
- [x] 3 runs in a row, all passing: 21/21, 21/21, 21/21

## M6 plan and checks
Plan: audit dependencies, test input and rate limits and error answers, scan git history for secrets, measure
contrast on every screen by day and night, time 20 simulated trips at once. Fix what is serious. Write the docs.
- [x] dependency audit  - [x] input and rate limits  - [x] errors  - [x] secrets in history
- [x] accessibility  - [x] 20 trips  - [x] README, architecture, demo script, known limits

M6 findings: npm audit 0 vulnerabilities. pip-audit: setuptools upgraded to 84.1.0; Pillow 13.0.0 has CVE-2026-137940
with no fixed version listed (the server never opens uploaded images). Git history: no `.env` value and no key-shaped
string; one empty `.env` was once committed and removed (0 bytes). Added limits: 30 trip starts a minute, old login
failures forgotten, 16 KB WebSocket messages. Contrast and labels checked in the browser, day and night.

## M7 plan and checks
Plan: fresh clone of the branch, follow only the README, fix until it works, check reported numbers against files.
- [x] setup and `start.py` from the clone, without bus recordings  - [x] demo script walked in Edge
- [x] `pytest` in the clone: 247 passed  - [x] `pytest e2e` in the clone: 23 passed (second run; first had the race)
- [x] 3 runs in a row on the final code: 23, 23, 23 passed  - [x] numbers checked against results/

The build is complete. See MORNING_REPORT.md.

## Fix round 1 (gates, wrong way, restart, recorder)

Approved by the user: the two changed tests from the master build. No merge. The recorder is not touched.

Plan, smallest version of each:
1. Gates: the engine knows each gate (private or no access, tagged locked, operator mark). Locked = blocked.
   Private = only for trips that start or end behind it. Other gates: gate-free route if it adds at most
   `gates.max_added_s` (180, ASSUMPTION). Operator marks are stored events with reason, version and audit.
2. Wrong way: compare movement over several fixes with the route's direction, also within 40 m.
3. Restart: save each active trip; reload, recheck closures and gates before serving; keep alert ids.
4. Recorder: cause from its log; `status` says plainly when it is not running.
5. Browser scenarios for 1, 2, 3.

Pass checks:
- [x] backend/tests/test_fixround.py (written before the code) passes; all earlier tests pass unchanged
- [x] 500 trips: gate routes before and after, added time, 0 rule breaks, A* equal to Dijkstra
- [x] noise check: stopped or forward vehicle is not called wrong way; backward one is
- [x] browser set passes 3 times in a row; screenshots looked at
- [x] review of the full diff finds nothing serious

**PASSED.** 294 unit tests; 26 browser scenarios three times in a row (26, 26, 26); 500-trip benchmark with 0 rule
breaks and 0 A* mismatches. Review found and fixed: a gated way in taken although a gate-free one existed; passed
gates still shown; wrong way judged against the road direction at the furthest point, not the current one.

## Fix round 2 (locked gates, labels, Ctrl+C, signals, screenshots)

Plan: tagged `locked=yes` blocks until marked open; "no confirmed route: locked gate" with the gate shown and an operator
alert; labels from mapped names; one Ctrl+C ignored; children in their own consoles; screenshots in `frontend/results/review/`.

Pass checks:
- [x] backend/tests/test_fixround2.py (written before the code) passes; earlier tests pass (one changed, DECISIONS 34)
- [x] 500 trips: gated routes, trips without a route, added time; every hospital reachability checked
- [x] browser set passes 3 times in a row; screenshots looked at
- [x] review of the full diff finds nothing serious

**PASSED.** 315 unit tests; 28 browser scenarios three times in a row (28, 28, 28). 500 trips: 140 of 497 routes pass a
gate, 3 trips without a route. Review found and fixed: no new alert when a gate was opened and later locked again.

## Design round 1 (driver and operator screens)

Plan: check the turn instruction; follow-the-vehicle navigation that fits 390 x 844; say why a route changed; nearest
hospitals; equal status buttons, closure confirmation in the panel with the exact section; ambulances, filters and a
Gates tab; road names; Hindi gate wording; before and after pictures in frontend/results/review/round1/. Routing, closure and
permission rules are not changed; the recorder is not touched.

Pass checks:
- [x] backend/tests/test_design.py and browser scenarios 28-32 (end-trip confirmation, reason, section, equal buttons) pass
- [x] all earlier tests pass (changed steps and words: DECISIONS 40)
- [x] browser set passes 3 times in a row
- [x] every screen looked at, at 390 x 844, 360 x 640 and 1366 x 768, day, night and Hindi
- [x] review of the full diff finds nothing serious


Left open: at 360 x 640, the 7-second route-change view can draw the "Safdarjung Hospital" name over the
"Closed" label (frontend/results/review/round1/after/driver_5_new_route_360_day.jpg). "Bus data:" on the route preview is
still English on Hindi screens.

## AI report reader (and three small fixes)

Plan: write 80 test reports first; a local open-weight model extracts words and values; code checks them against
the text and matches names to our map; the person checks and sends. Model off or failing leaves the plain form.
Fixes: nothing over "Closed" at 360 x 640; "Bus data:" in Hindi; hospital duplicates joined, doubtful ones apart.

Pass checks:
- [x] backend/tests/test_reader.py, backend/tests/test_hospitals.py and browser scenarios 33-41 pass
- [x] dev results reviewed and tuned on the 40 dev reports only; the 40 test reports run once
- [x] AI compared with the keyword baseline, per field and language
- [x] all unit tests pass; browser set passes 3 times in a row, at the end

## Combined round

Pass checks:
- [x] A: the cause of "GPS lost ... Route withdrawn" found; the ambulance moves while the operator window is used; a
      route from the last known position for up to 60 s (backend/tests/test_gps.py, browser 42-43)
- [x] B: one traffic interface with source and age; TomTom terms read and the source not used; live bus file;
      SIMULATED traffic control (backend/tests/test_traffic.py)
- [x] C: rerouting by time, spoken in English and Hindi (backend/tests/test_reroute.py, frontend/e2e/test_reroute_e2e.py)
- [x] C9: 200 SIMULATED trips compared; worse trips counted (backend/results/reroute/summary.md)
- [x] D: hospitals listed for checking, main hospitals first, route-change view, roundabout wording, layout fixes
- [x] E: AI report reader (above)
- [x] end: all unit tests; browser set 3 times; changed screens looked at in day, night and Hindi

End check, 2026-12-24: 402 unit tests passed. Browser set (test_e2e 45, test_reroute_e2e 10, screens 33) passed 3
times in a row. Looking at the screens then found two faults (buttons over the small route-change view; saving and the
two times rounded apart). Both fixed; test_e2e and test_reroute_e2e passed once more, not three times.
Left open: at 360 x 640 the route-change view is very small and the markers crowd the new route. Two test-server
shutdowns printed a websockets InvalidState warning in a thread (rounds 2 and 3); the tests passed.

## Overnight round (2026-12-24)

### 1. Remove TomTom code
Expected: no TomTom in backend/src/ or frontend/web/; other/docs/tomtom_terms.md stays; no other traffic company; traffic tests pass.

### 2. How long slowdowns last (recorded bus data)
Expected: a slowdown is a road link under 0.6 of its own usual speed for the day, from bus speeds with stop time left
out, links with traffic signals left out, at least 5 buses in a 15 minute window. Only slowdowns seen both starting and
ending count. With fewer than 100 of those or fewer than 3 days, the report says so and says how much more is needed.

### 3. Smarter route changes
Expected (written before the code):
- A jam within 60 s of driving counts in full; further away it counts less, the further the less.
- A confirmed closure changes the route at once, as before.
- Needed saving is larger for old, weak or far data, smaller (never under 45 s) for near and confirmed.
- With the new settings switched off the engine behaves exactly as before; all current tests pass unchanged.
- Tune on 300 simulated trips, then one run on 500 new ones: never change / old rule / new rule / perfect router.
- "Clearly better than never changing" means both: the 95% interval of the mean saving is above 0, and at least twice
  as many trips are helped by 30 s as are made worse by 30 s. If not, traffic only offers a route, never takes it.
- [x] Done. 500 new SIMULATED trips: new rule 20.8 s mean saving (95% 12.7 to 29.2), 62 helped, 24 worse, so clearly
  better than never changing; old rule 22.1 s, 81 helped, 45 worse; perfect router 73.7 s. DECISIONS 74 to 76.

### 4. Bus data windows
Expected: 15, 20 and 30 minutes compared on main-road coverage and on how well they predict the next buses; "limited
traffic data" shown when more than half a route's length has no bus speed.
- [x] Done. backend/results/eta/windows.md; the app keeps 15 minutes (DECISIONS 73).

### 5. Screens
Expected: at 360 x 640 the route-change map is at least 1.5 times as tall as now; no marker label over the new route's
middle; no "min" on Hindi screens.
- [x] Done. Looked at day, night and Hindi at 360 x 640; map about 270 px (was about 162).

### 6. Demo ready
Expected: the 3 minute script works from a fresh start; START_HERE.md fits one page.
- [x] Done. Followed on a fresh start with the AI reader on; two faults found and fixed (DECISIONS 77, 78).

### End check
- [x] First full browser run: 3 failures in each of 3 rounds. Two came from the road-name change (DECISIONS 79), fixed.
  The third (Hindi night reroute) passes since; its cause is not proven.
- [x] After the fix: 429 unit tests passed; 90 browser tests passed in each of 3 rounds. Demo script followed again.

## Final fixes (2026-12-24)

Expected results, written before building:
1. A bus pass 25 minutes old counts; one 31 minutes old does not. The app keeps the window itself (no recorder change);
   it never opens the hour file the recorder is writing. The driver screen always says how old the bus data is, or that
   there is none.
2. Rerouting rule unchanged.
3. 500 new trips (new seed) run once after all code changes; same table; nothing tuned afterwards.
4. A report with no direction warns only: no delay, offer, reroute or block. Closing or partly closing needs a road and a
   direction (or both directions), refused by the server without them. Only those segments are blocked. Map, card and red
   button name the same road.
5. The question reads like "Close <road>, towards <place>, from <A> to <B>?".
6. Text names road X, "Ahead on my route" is on road Y: two choices shown, Send stays off until one is picked.
7. Cause of the Hindi night failure shown by reproducing it; then 20 passes of 20.
8. No TomTom key name in code or docs.

End check (24 Dec, 21:20):
- [x] 1 Window: backend/tests/test_window.py. On real data, 30 min gave speeds on 2 segments where 15 min gave 0.
- [x] 2 Rule unchanged.
- [x] 3 backend/results/reroute/final500.md, run once.
- [x] 4 backend/tests/test_closing.py and browser tests. [x] 5 Question seen in screenshots.
- [x] 6 Browser test and frontend/results/review/ai_reader/5_which_road.png.
- [x] 7 Reproduced with the road-name bug put back; 20 passes of 20 with today's code.
- [x] 8 No TomTom key name in tracked code or docs.
- [x] Unit 443; browser 47 + 11 + 33, three rounds, all passed. Demo script followed from a fresh start.
- [ ] Open: the accident browser test fails when run alone (also on 310d610). Needs a decision before changing it.

# Ambulance workflow: backend and ML (branch `ambulance-workflow`, from `master-build`)

Resume from here. Screens are built by somebody else: do not touch `frontend/web/`.

| part | status |
|---|---|
| Backend: referral to handover, live events, SIMULATED alerts, times, audit | works in `backend/scripts/run_workflow.py`, scenarios normal, forgot and basic |
| Note to form | measured on few, made-up notes: `ML/results/notes/README.md` |
| Arrival estimate, shortlist | work; accuracy not measured |
| Step delay prediction | not trained, plan in `ML/STEP_DELAY_PLAN.md` |
| Handoff in `frontend/handoff/` | written; API.md, EVENTS.md, types and openapi.json come from `backend/scripts/make_handoff.py` |
| Round 2: alerts from the real position, `--same-wifi`, recorder status repaired, `ML/data/check_notes.csv` | done; no real phone tried, recorder not started, notes not checked yet |
| Backend testing, 11 areas (`backend/tests/test_wf_*.py`, `backend/scripts/load_transfers.py`) | done, results in `other/docs/backend_test_plan.md`; handoff 1.3.0 |
| Ambulance stuck as busy; "sure" or "please check" on AI fields | done; handoff 1.4.0; 1033 tests and the 3 workflow runs passed (27 Dec 2026) |
| Measuring the AI on the 30 notes | done: 173 of 180 fields right; then improved on 40 new notes, 106 of 120 on 20 unseen ones; handoff 1.4.1 |
| Blood words, staff type while the AI reads, `other/docs/PROJECT_SUMMARY.md`, backup check | done; handoff 1.5.0; 1165 tests and the 3 workflow runs passed; 15 new notes: 89 of 90 fields, blood 9 of 9 |
| Check after the move to four folders | done 28 Dec 2026: 1168 tests, 58 browser tests, 3 workflow runs and 1 with the real AI passed; a fresh copy set up from `SETUP.md` works; line ends fixed (decision 147) |
| Open | the GitHub repository is PUBLIC and lacks this branch: the owner makes it private, then pushes; slowest answer with 20 cases at once is 1.8 to 4.0 s (own limit 3 s); Hindi not checked by a person (`other/docs/hindi_review.md`); AI measured on few made-up notes, slowest reading 18.9 s of 20 s; no real phone tried |

After changing `backend/src/workflow_api.py` or the events: `run_workflow.py --save-examples` for all three scenarios, `make_handoff.py`, and a line in CHANGELOG.md.

## Full test of backend and ML (28 December 2026)

Resume from here with "continue". Before: 1168 tests, slowest of 20 cases at once 1.9 to 2.9 s (4 runs), 30 new practice notes 161 of 180 fields.

| step | status |
|---|---|
| 1 starting point | done |
| 2 find bugs, 4 loop | rounds 1 to 7 done; 4 and 7 were clean, 5 and 6 each found missed words in the note reader (mended). The owner stopped the loop in round 8. Old ML parts give the same results |
| handoff | 1.5.2 written |
| 3 AI notes | improved on `practice2_notes.jsonl` only. `final2_notes.jsonl` (20) is NOT run yet: run it once at the very end, change nothing after it |
| 5 final check | stopped by the owner. Done: all tests once on the last code (1538 pass), documents, secret check. NOT done on the last code: tests 2 more times, 3 workflow runs, AI run, speed runs, final2 notes, fresh copy check |

## Gurugram V1 (28 December 2026)

| phase | status |
|---|---|
| 0 audit | done: `docs/V1_AUDIT.md` |
| 1 installation, Docker, roads, database, outside services | done: `docs/DEPENDENCY_STATUS.md` |
| 2A five hospitals, 18 access features, 2D and 3D map, previews, operator checks | done. 0 access points verified; ambulance routing off |
| bus recordings | audited: 0 of 1,099,268 records are in Gurugram (`docs/DATASET_AUDIT.md`) |
| tests | 1,614 of 1,614 pass (1,538 old, 76 new); browser test of the new page passes |
| new screens joined to the server | done: `docs/FRONTEND_BACKEND_INTEGRATION.md`, `docs/BROWSER_TEST_REPORT.md`. One address for all: http://127.0.0.1:8000/. 1,649 server tests, 48 shared tests, 58 older browser tests and all new browser steps pass |
| real data only, all maps, traffic-aware ways, places of real phones, PostgreSQL | done: `docs/PHASE_4_AUDIT.md`, `docs/REAL_DATA_AUDIT.md` |
| phone app, Windows app | phone app rewritten, not run on a phone; Windows app works, installer built |
| government data | road map measured, import ready and off: `docs/ROAD_NETWORK_VALIDATION.md`, `docs/GOVERNMENT_DATA_REQUIREMENTS.md` |
| tests of the last code | 1,760 of 1,760 pass; on PostgreSQL 666 of 666; browser steps in `docs/BROWSER_TEST_REPORT.md` |
| phase 5: words, routes, all screen sizes, test journeys, phone app repairs | done: `docs/PHASE_5_REPORT.md` |
| zero-cost mode: no service that can send a bill is asked | done, on by itself: `docs/ZERO_COST_AUDIT.md` |
| tests of the code with phase 5 and zero-cost mode | 1,801 of 1,801; on PostgreSQL 666 of 666; shared 54; older browser tests 58 |
| phase 6: overview, reports, own map, words, contrast, touch sizes | done: `docs/PHASE_6_REPORT.md`. 1,809 tests, 666 on PostgreSQL, 66 shared |
| phase 8: new map from our own tiles, separate simulator, drives that react to traffic | done: `docs/PHASE_8_MAP_REPORT.md`. 1,851 tests, 667 on PostgreSQL, 66 shared, 58 older browser tests |
| zero-cost mode switched off by the owner: Google, Mapbox, Mappls, Cesium on, with daily limits | done. Mappls answers 401 until this computer's address is allowed in its console |
| redesign, phases 0, 1, 2 and 2b: 3D city, new live map, traffic on the way in front of the ambulance | done, accepted by the owner |
| redesign, phase 3: Patients, Send a patient and the other sheets, computer and phone, day and night | done |
| redesign, phase 4: road reports, evidence, decision and activity log; no cameras and no signals (no data) | done |
| redesign, phase 5: old look removed from the dashboard | done |
| phase 6 of the owner's last plan: everything useful moved into the new screens, new browser tests, `frontend/web` removed | done 29 Dec 2026: `docs/BROWSER_TEST_REPORT.md`, decisions 247 to 258. The old code is in the local branch `backup/legacy-frontend` |
| tests of the last code (29 Dec 2026) | 1,861 of 1,861; on PostgreSQL 669; shared 67; new browser tests 161 of 163 (open: Hindi time sign partly under "Clear" on a phone) |
| README with film, banner and charts; page with 3D and hover effects `other/showcase/index.html` | done |
| Owner's fixes: Google first, routes, directions, simulator, sharp text | done: Google Maps opens first with Mapbox behind it; main roads instead of lanes; next turn, list of turns, Re-center; simulator starts with a button and drives like a navigation screen; larger times with the arrival clock; sharp text | 
| next | waits for the owner. Open: `docs/REMAINING_MANUAL_WORK.md`, `docs/MANUAL_REQUIREMENTS.md` |

The owner approved the push of `master-build` on 29 December 2026.
