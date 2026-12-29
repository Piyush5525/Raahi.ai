# Browser and system tests

29 December 2026. For the owner and for whoever tests next.

# Newest round: the finished screens

New tests in `frontend/e2e` replace the 58 tests of the older screens, which are removed with `frontend/web`. They run in Microsoft Edge with Playwright, start their own servers and use a database that is thrown away. No page may ask another address, so nothing can cost money. Run them with `backend\scripts\dev.ps1 browser`.

| Tests | Result |
|---|---|
| New browser tests | 161 of 163. The two that fail are one fault, by day and by night: in the Hindi practice drive on a phone, the time sign lies partly under the small word "Clear". Most were run again after the last change; the owner then stopped further test runs |
| Server, rules, roads, ML | 1,861 of 1,861 |
| The transfer rules on PostgreSQL | 669 of 669 |
| Shared client | 67 of 67 |
| Types: shared, web, phone | no error |
| Every tab of all six roles on the running server, computer and phone size | no error in the console, nothing covered or too pale. The maps of Google and Mapbox were blocked here, and Routes with Google was opened once by itself |
| Windows window | opens on the sign-in page |

| What the owner asked for | Tested in |
|---|---|
| All six roles, sign-in, permissions | `test_roles.py` |
| Complete transfer, five people, records, average times | `test_transfer.py` |
| Map drawing and use, labels, zoom, 3D and top view | `test_map.py` |
| Position lost and back, wrong way, locked gate, another way taken or refused, voice, Hindi | `test_drive.py` |
| Reports, checking, closing, reopening, gates, reports in own words | `test_roads.py` |
| Simulation: start, pause, go on, reset, traffic, accident, closure; no write to real data | `test_simulation.py` |
| Every page by day and by night at 360, 390, 820 and 1440 wide: contrast, cut text, covered buttons, touch size, keyboard | `test_layout.py` |
| Server away and back | `test_transfer.py` |

Faults that these tests found, all mended: the offer of another way was below the first phone screen; the time of the other way was hidden; the operator did not see that a machine had read the words of a report; "closed ahead" was said when the driver had only left the way; a form stayed open after sending; pale words at night; zoom buttons over the top bar on small phones; the list of patients was pressed together once average times appeared; signs on the map stood half under other parts on phones; a place sent while a practice drive was being ended could show a wrong fault; a practice drive that was ended elsewhere could stay on the screen.

**What this does not show:** a real phone, a real drive, a real voice, real traffic, or a person who reads Hindi. Phone sizes were set in a desktop browser. The AI reader was played by a stand-in.

# Round of 28 December: live operation

The pictures of this round are in `other/docs/screenshots` on this computer only, because they show Google and Mapbox maps.


Microsoft Edge with Playwright, against a separate server with a database made for the test and dropped after it. No test record entered your real database.

| Real | Set by the test |
|---|---|
| server, rules, PostgreSQL, Redis, both WebSockets, roads, hospitals, Google, Mapbox, Cesium | the people who type; the position that the browser gives; patient codes |

| Test | Steps passed |
|---|---|
| Whole transfer: ambulance registered, hospital says what it can take, request, answer, assignment, position, pickup, handover, finish | 19 of 19 |
| Maps, a report that nobody checked, a closure, both providers' ways through it, reopening, two people at once, a driver's rights | 31 of 31 |
| Faults: no permission for the place, provider limit reached, no Mapbox, wrong password, session over, no internet, connection comes back, wrong role, no sign-in, simulation refused | 17 of 17 |
| An old way is marked old | 4 of 4 |
| Windows app | 5 of 5 |
| All pages in 8 sizes, by day and by night | 178 pictures, nothing cut off |

Messages in the browser's console: the refusals (401, 403, 409) and broken connections that the test provokes, and once a warning by the browser about its own cache. No page error.

The pictures were taken shortly before the last two small repairs (the count of open reports, and the server address in the Windows app). All other checks ran on the final build.

**Real provider tests** (not in the automatic tests, because they cost requests): Google 20 of 20 directions, Mapbox 20 of 20 and 12 main roads, twice; Mappls one pair and one table, twice. See `TRAFFIC_ROUTING_VALIDATION.md`.

## Automatic tests

Outside services are played by stand-ins here; no request leaves the computer.

| Tests | Result |
|---|---|
| Server, rules, ML | 1,760 of 1,760, in 54 files |
| The transfer rules once more on PostgreSQL | 666 of 666. The first run found two faults, both mended (`PHASE_4_AUDIT.md`, 11 and 13); those files were run again and pass |
| Shared part of the screens | 48 of 48 |
| Type check: shared, web, phone | no error |
| Older screens in a browser (`frontend/e2e`, one file at a time) | 58 of 58 |
| Migration up, down and up again | passes; going down is refused while there are records |

## Not tested

A real phone, a real drive, the installer, the rush hours, many users at once in live operation, and a person with a screen reader.

# Earlier round, with made-up ambulances

In Microsoft Edge with Playwright, against a separate test server with its own databases. The simulation in this part is now only in the demo.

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
