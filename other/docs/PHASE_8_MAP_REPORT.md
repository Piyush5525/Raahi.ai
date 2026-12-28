# Phase 8: a new map, a separate simulator, and drives that react to traffic

29 December 2026. For the owner. A prototype: not for real patients or emergency drives.

**Result:** the map now shows the real city from free OpenStreetMap data on this computer. The simulator is a server of its own that cannot touch real records. Zero-cost mode stayed on, and the browser tests blocked and counted outside requests: none reached a paid service.

## 1. Problems found

| Problem | Cause | Now |
|---|---|---|
| The map looked empty | it was a drawing of the main roads only, without buildings, parks, water or sectors | a full map from our own tiles |
| The simulation could not be opened | it existed only on a demo server that nothing pointed to | "Simulation" is in the main menu and shows how to start and open it |
| Cesium 3D had an empty ground and thin roads | without the paid Cesium ion service nothing was drawn under the lines | ground, roads and buildings from our own tiles |
| The OpenStreetMap credit could not be read on Cesium | a style clipped it to 2 pixels. This was an older fault | readable |
| On a phone, hospital names jumped off the screen | cards scrolled out of sight still counted as covering the map | only what is visible counts |
| Simulated traffic did not say why a route was kept or changed | the server gave only a short warning | each decision comes with its numbers |
| Two buttons did the same (Try again, Refresh route) | added one after the other | one button |
| A yellow notice could cover the safety warning | both stood at the same place | the warning moves below it |

## 2. What changed

**Map (2D and 3D).** Road classes with proper widths, road names, NH and SH signs, 134 sectors, villages, metro stations, parks, water, land use, bridges and service roads as OpenStreetMap marks them, and 129,472 building outlines. Smooth zoom and turning, compass, scale, day and night, and road reports that lie close together are grouped. Names avoid each other, the route and the cards.

**Building heights.** OpenStreetMap knows only 394 of them. All others get the same low height in 3D. The map menu says that this is only illustrative.

**Routes.** Every change shows the whole route with both hospitals, beside the cards. The chosen way has moving arrows, the others are grey, and a click on a grey way chooses it. "Live traffic unavailable" stays, and assumed speeds are never called live traffic.

**Cesium 3D.** Works without any account. If the browser has no WebGL, the plain 2D map appears and says so.

**Simulator.** Two hospitals, start, pause, resume, reset, 1×, 2×, 5×, 10×. Tap a road and set free flow, moderate, heavy or severe traffic, a blockage, construction, an accident with the road open or closed, a closure or an unverified report, with direction, length and duration. GPS loss and loss of the traffic feed can be tried too. Time left, arrival, delay, distance, the road already driven, other routes and a log are shown.

## 3. Pictures

They are on this computer only, in the folder `data/phase8` (not on GitHub).

| Picture | Shows |
|---|---|
| `before_after_desk.jpg`, `before_after_phone.jpg` | the map before and after |
| `m_near.jpg`, `m_near3d.jpg` | the new map close up, 2D and 3D |
| `c_3d.jpg`, `c_near.jpg`, `c_night.jpg` | Cesium by day and by night |
| `last_desk.jpg`, `last_phone.jpg`, `last_land.jpg` | the simulator during heavy traffic |
| `last_closed.jpg`, `s_gps.jpg`, `s_arrived.jpg` | a closed road, lost GPS, arrival |
| `after/` | every page of every role |

## 4. Tests

| Test | Result |
|---|---|
| All 20 directions between the 5 hospitals: both ends in sight, on computer, phone, phone held sideways and in the simulator on a computer | 20 of 20 on each |
| All 20 directions with a road closed in the middle: the closed road is never used | 20 of 20 |
| Scenario 1, small accident: a warning; another way is offered only if it saves enough | pass |
| Scenario 2, closed road: left out, a new way must be taken | pass |
| Scenario 3, heavy traffic: times are compared, 24.5 against 17.7 minutes in the test | pass |
| Scenario 4, road opens again: no change back and forth | pass |
| Scenario 5, unverified report: a warning only, the road is not closed | pass |
| No way left: it is said plainly, and no route is invented | pass |
| The vehicle follows the road without a jump, and the four speeds are right | pass, largest step 0.7 pixels |
| The simulator refuses real records, and PostgreSQL itself refuses its writes | pass |
| The real server refuses the simulation | pass |
| Contrast, touch size and overlaps, 23 pages, day and night | no fault left |
| Every page of all six roles, computer and phone | 74 of 74 |
| All backend and ML tests | 1,851 of 1,851. In the full run of 1,850 one failed, because the new version number of the API stood in one place only; it was corrected and its file passes. One more test was added after that run |
| Transfers and live operation on PostgreSQL | 667 of 667 |
| Shared code of web and phone app | 66 of 66 |
| Older browser tests | 58 of 58 |

One older test changed on purpose: the count of the server's addresses, because the map has new ones.

**Not tested:** a real Android phone. None was connected. The phone results come from a browser with the size and touch of a phone.

## 5. Speed

Measured on this laptop, in a browser without a visible window.

| Map | Frames a second while dragging | Memory of the page |
|---|---|---|
| 2D | 143 | 22 MB |
| 3D with buildings | 144 | 27 MB |
| Cesium with buildings | 144 | 51 MB |

The map was ready 1.2 seconds after opening the page. Changing pages eight times added 3 MB. A slower laptop or an old phone was not measured.

## 6. Real and simulated

| | Real workspace, port 8000 | Simulator, port 8100 |
|---|---|---|
| Transfers, ambulances, positions, reports | real records | none. It refuses to read or write them |
| Traffic | "Live traffic unavailable" | made up by the person who practises |
| Vehicle | only the place a real phone sends | moves along the road by itself |
| Travel times | assumed speeds | assumed speeds, slowed by the made-up traffic |
| Saved | yes | nothing except the sign-in |
| Sign on the screen | "Hospital access unverified" on routes | "SIMULATION ONLY", always |

The speeds of simulated traffic (100, 60, 35 and 20 % of the assumed speed) are assumptions for practice.

## 7. Still needed from people

| What | Why |
|---|---|
| Ambulance entrances checked at each hospital | no route may guide an ambulance before that |
| Building heights: free, by adding them to OpenStreetMap, or from the city (GMDA) with permission | 3D shows real heights for 394 buildings only |
| Names of small roads: free, by adding them to OpenStreetMap | many small roads have no name there |
| A traffic source that is free and allowed for this use | without it there is no live traffic |
| A test on a real Android phone | `dev.ps1 phone` prepares it |

Known limits: Cesium shows no road or sector names and no moving arrows; the normal 3D map does.

## 8. Start both workspaces

In PowerShell, in the main folder of the project. Each server needs its own window.

```powershell
# once, for the map: about 70 MB from OpenStreetMap (already done on this computer)
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 land

# database, then the real workspace: http://127.0.0.1:8000/
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend

# second window, the simulator: http://127.0.0.1:8100/
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 simulator
```

The sign-ins are the same in both. The passwords are in `backend\.env`.
