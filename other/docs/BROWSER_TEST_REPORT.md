# Browser test of the new screens

28 December 2026, in Microsoft Edge with Playwright, against a separate test server with its own databases. For the owner and for whoever tests next. Pictures are in `other/docs/screenshots` on this computer only.

**Result:** every step below passed in the last run. No page error and no failed request, apart from the wrong password and the wrong token that the test sends on purpose.

| What was real | What was simulated |
|---|---|
| server, rules, databases, both WebSockets, Gurugram roads, five hospitals, Mapbox map, Mapbox live traffic | patients, ambulances, beds, the moving ambulance, GPS, every event in the page "Simulation" |

No person tried it, no real phone was used, and no call, message or alert went out.

## Transfer, five accounts at the same time

| Step | Seen |
|---|---|
| Sender picks a made-up patient, sees four hospitals with times, chooses Medanta, ticks the check, sends | patient code instead of a name |
| Receiver sees it at once, accepts, ticks what is ready, names the entrance | the dispatcher is told at once |
| Dispatcher sees free ambulances with time and warnings, sends AMB-01 | |
| Driver accepts, checks equipment, starts, gets the way with turns | guidance is still there after a page refresh |
| Pickup, patient on board, leaves | sender, receiver and authority see the ambulance move |
| Authority: "I have seen this", "We are clearing the way" | the page holds no patient code |
| Driver asks for help, dispatcher answers | |
| Arrival, handover, "Patient received" | transfer finished |

## Roads

| Step | Seen |
|---|---|
| Driver reports an accident at a place | refused until "we are stopped" is ticked |
| Not yet checked | the route Medanta to Fortis stays 5,593 m, with a request to check |
| Operator closes it without a road | refused |
| Operator closes one road, north-east only | that way becomes 6,643 m, around the closure; the other direction does not change |
| Operator reopens without new confirmation | refused; with it, 5,593 m again |

## Everything else

| Check | Result |
|---|---|
| Sign in and out, all six roles, wrong password | pass |
| Refresh keeps the sign-in; Back works; a page of another role leads to the own first page | pass |
| Sign-in no longer valid | back to the sign-in page, with the reason |
| All 20 directions between the five hospitals | a way for each: 16 with alternatives, 4 without |
| Hospital search, all five marks, grouped marks when zoomed out, gates only close by | pass |
| 2D, 3D, night | pass |
| Live traffic at nine places | 90 to 100% of the main roads have information |
| Traffic blocked | "Not available. This does not mean that the roads are clear" |
| Mapbox blocked; browser without 3D | flat map by itself, with the reason |
| Live connection cut | says so, connects again by itself |
| Server answers with errors | the last list stays, with the error |
| Phone 390, tablet 820, laptop 1280 wide: 30 pages | nothing cut off, nothing too wide |
| Older pages `/classic/`, `/ops/`, `/drive/`, `/gurugram/` | open. `/ops/` and `/drive/` ask for a second sign-in |

## Simulation

| Event | What the page did |
|---|---|
| Heavy traffic | 25 to 28 min instead of 14 to 15; offered a way that saves 8 to 11 min; taken after a click |
| Small accident, road open | warning, route stays |
| Accident nobody checked | asks for a check, route stays |
| Road works | offered a way that saves 5 min |
| Road closed | "closed ahead", another way offered, taken after a click |
| Road opens again | the first way is fine again |
| GPS lost | last place in grey, time not shown; back when GPS is back |
| Traffic feed down | says that times may be too short |
| Another way, pause, speeds, reset, click on a road | work |

The violet badge "SIMULATION. Nothing here is real." stays on the whole time.

## Automatic tests

| Tests | Result |
|---|---|
| Server, rules, ML (`pytest`) | 1,649 of 1,649. 35 are new, 34 of them in `backend/tests/test_gurugram_app.py` |
| Shared part of the screens (`npm test` in `frontend/apps`) | 48 of 48. 15 are new |
| Older screens in a browser (`frontend/e2e`) | 58 of 58, after one repair: 57 passed at first, and the test with the real AI model failed (mistake 13); it passes now |
| Type check: shared, web and phone app | no error |

## Mistakes found and mended

| | What was wrong |
|---|---|
| 1 | The friend's package list was incomplete, so a clean install failed |
| 2 | The new screens called addresses that the server does not have |
| 3 | A hospital without access data emptied the whole page. Now it shows "Not checked", and any future mistake in one page shows a message instead of an empty screen |
| 4 | In the simulation, the offer stayed after the new way was taken |
| 5 | A small accident on an open road offered a detour |
| 6 | Long routes ended under the side cards |
| 7 | On phones the zoom buttons covered a card, and the destination could hide in a group mark |
| 8 | A place with an Arabic-only name appeared as a junction |
| 9 | "unnamed road, ..." stood before the real road name |
| 10 | Small streets in the traffic view hid the main roads |
| 11 | After a closure, the simulated ambulance of a real transfer kept its old way |
| 12 | The first start of the Gurugram map was repeated each time |
| 13 | The AI model could be loaded twice at the same time, which filled the graphics card and made it too slow to answer |
