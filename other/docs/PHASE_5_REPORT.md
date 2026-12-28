# Phase 5 and zero-cost mode

28 December 2026. For the owner. A prototype: not for real patients or emergency drives.

**Result:** the screens are clearer and work on all tested sizes, all six roles work together, and RAAHI can no longer cause costs at a map company. Not yet confirmed: a real phone, and how right the travel times are.

## 1. Repaired

| Fault | Now |
|---|---|
| Any page could load a paid map by itself | zero-cost mode is on by itself (`ZERO_COST_AUDIT.md`) |
| Traffic shares added up to 101% | always 100% (`TRAFFIC_CONFIDENCE_AUDIT.md`) |
| Routes not in order of time | sorted (`ROUTE_COMPARISON_VALIDATION.md`) |
| Marks and names under buttons, ends of the route out of sight | repaired (`UI_REFINEMENT_REPORT.md`) |
| Verified closures always shown as 0 | counted (`INCIDENT_LIFECYCLE_TESTS.md`) |
| A report sent twice was not said to be one | said, on the web and in the phone app |
| Map menu under the panel on a phone held sideways | on top |
| Seven security warnings in the phone app | none left (`PHONE_TESTING_GUIDE.md`) |
| The phone app drew a rough sketch of the roads without Mapbox | the real OpenStreetMap roads |

New: test journeys without a patient (`FIELD_VALIDATION_GUIDE.md`), System health, and `dev.ps1 phone`.

## 2. Remaining

No fault is known that stops a role from working. Limits that stay:

- No live traffic, by your rule. The times use assumed speeds and can be much too short in heavy traffic.
- 0 of 5 hospitals has a checked entrance. All routes are previews.
- Incidents come only from RAAHI's own users.
- If the phone app is closed during a test journey, that journey is lost.
- Google, Mapbox and Cesium pictures were not looked at again after the changes.

**"Message channel closed" in the browser console:** it did not appear in any test, in a browser without extensions. RAAHI's code does not use the browser function that writes this text; it is known from browser extensions. To confirm it, open RAAHI in a private window without extensions.

## 3. Tests

| Test | Result |
|---|---|
| Backend and ML, automatic | 1,801 of 1,801. In the full run one failed: an older test did not expect zero-cost mode. It now checks both modes, and its file passes |
| Transfers and live operation on PostgreSQL | 666 of 666 |
| Shared code of the web and phone app | 54 of 54 |
| Older browser tests | 58 of 58 |
| One whole transfer with four people at once | 19 of 19 |
| All six roles, 37 page openings, and 9 kinds of request that only some may make | no page fault; every refusal was right |
| Road report, closure, new route, reopening; map layers | 18 of 18 |
| Things that go wrong: GPS refused, no internet, live connection lost and back, ended sign-in, wrong password, no rights | 14 of 14 |
| Seven screen sizes, 40 views | no fault |
| Test journey with made-up positions | works from start to end, and is rightly not counted: too short |
| Windows app | 4 of 4 |
| Phone app | type check and Android bundle pass. **Not run on a phone** |

All browser tests ran in separate databases that were thrown away. Your normal database got one new, empty table (for test journeys) after a backup: `data/backups/raahi_before_0004_2026-12-28.dump`.

## 4. The six roles

All six were signed in at the same time, each in its own browser.

| Role | Can do, tested | Refused by the server, tested |
|---|---|---|
| Sending hospital (`sender`) | send a patient, follow the transfer | drivers, ambulances, road reports of others |
| Receiving hospital (`receiver`) | say its capacity, accept, confirm arrival | sending a patient, drivers |
| Ambulance service (`dispatcher`) | register ambulances, assign one, see GPS | capacity of a hospital, a driver's own position page |
| Driver (`driver`) | GPS on and off, all steps of a job, report a road, test journeys | ambulances, capacity, the operator's list |
| Operator (`operator`) | check reports, close and open roads | patient transfers, ambulances |
| Authority (`authority`) | open and close roads, see emergencies | patient transfers, ambulances |

A road that the operator closed appeared on the other screens by itself, and the route went around it.

## 5. Next

What only you can do: `REMAINING_MANUAL_WORK.md`.
