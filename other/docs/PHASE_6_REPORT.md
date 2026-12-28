# Phase 6: clearer and easier to use

28 December 2026. For the owner. A prototype: not for real patients or emergency drives.

**Result:** every page of all six roles was opened, shortened and tested by day, by night, on a phone, on a phone held sideways and on a computer. Zero-cost mode stayed on: no request left this computer.

## 1. What changed

| Part | Now |
|---|---|
| Overview | Transfers, ambulances, hospital requests, incidents, closures, hospital readiness and GPS come first. Each role sees only its own. Technical numbers are in a "System health" part that is folded |
| Empty, old and unknown numbers | A real zero is a word ("None"), unknown is "Not available", old is "Last known". Never a zero that nobody counted |
| Road reports | Four stages of trust are kept apart: unverified, disagreeing, verified (open, partly blocked, closed) and reopened. "All reviewed" is gone |
| Reporting | Four short steps: place, type, access, send. Works with the keyboard alone |
| Our own map | Road names, NH and SH signs, 17 named places, clearer road kinds, one legend, H marks for hospitals |
| Routes | The chosen one is strong with arrows, others are grey, uncertain ones dashed, blocked ones red. Sorted by time, with the range. "Live traffic unavailable" is said once |
| Phone | Larger touch areas, shorter names in the bar, nothing overlaps |

The patch `Raahi-dashboard.patch` was read in full, applied and then improved further.

## 2. Faults found and repaired

| Fault | Now |
|---|---|
| **A road report was refused as soon as the place had one named road** (website and phone app) | the name is sent as words for the operator, and the report arrives |
| An unverified "traffic is moving" report was shown green, like a checked open road | shown as unverified |
| The table of ambulances was cut off on a phone | repaired |
| White words on light blue, and blue words at night, were too faint | all measured words have enough contrast |

## 3. Tests

| Test | Result |
|---|---|
| Backend and ML, automatic, with the zero-cost test | 1,809 of 1,809. In the full run one failed, because it counts the addresses of the server and one was added on purpose; the count was raised and its file passes |
| Transfers and live operation on PostgreSQL | 666 of 666 |
| Shared code of web and phone app | 66 of 66 |
| Contrast, touch size, overlaps: 23 pages, 4 screen sizes, day and night | no fault |
| All pages of all six roles, computer and phone, empty and with data | 148 of 148 openings without a fault |
| All six roles at once, and what each may not do | 20 of 20 |
| One whole transfer with four people | 19 of 19 |
| Report, closure, new route, reopening, map layers | 18 of 18 |
| Things that go wrong (no internet, ended sign-in, lost connection) | 14 of 14 |
| Report steps by mouse and keyboard, and visible focus | 14 of 14 |
| Overview when it fails, loads or is offline | 5 of 5 |
| Six screen sizes | no fault |
| Windows app | 4 of 4 |
| Requests to outside addresses | none in any run |

Pictures before and after: `data/phase6/` on this computer (not in Git).

## 4. What stays open

- No live traffic, by your rule. All times use assumed speeds.
- No hospital entrance is verified. All routes are previews.
- Tested in Edge with phone sizes, **not on a real phone**.

## 5. What only you can do

- Try the report form on a real phone.
- Check the hospital entrances on the spot.
