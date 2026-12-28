# Audit of phase 4

28 December 2026. For the owner. What was found, what was mended, and what is still not proven.

**Result:** the web application works from sign-in to a finished transfer with real data only. The phone app, a real GPS drive and the rush hours are not tested. RAAHI is not ready for real patients.

## Status of each part

| Part | Status | More in |
|---|---|---|
| Web pages for all six roles | WORKING AND VERIFIED | `BROWSER_TEST_REPORT.md`, `UI_UX_REVIEW.md` |
| Transfer from request to handover, several people at once | WORKING AND VERIFIED | `BROWSER_TEST_REPORT.md` |
| Google and Mapbox maps, traffic and ways | WORKING AND VERIFIED | `TRAFFIC_ROUTING_VALIDATION.md` |
| Mappls delay | PARTIALLY WORKING: it refused us for part of the day | `MAPPLS_INTEGRATION.md` |
| Incident feed for the city | BLOCKED BY EXTERNAL PROVIDER | `INCIDENT_PROVIDER_STATUS.md` |
| Road reports and closures by our own users | WORKING AND VERIFIED | the same |
| Positions of ambulances | WORKING AND VERIFIED in a browser; a real drive REQUIRES MANUAL ACTION | `GPS_TRACKING_STATUS.md` |
| Phone app | IMPLEMENTED BUT UNVERIFIED | `MOBILE_APP_STATUS.md` |
| Windows app | WORKING AND VERIFIED; installer not tried | `DESKTOP_APP_STATUS.md` |
| Hospital entrances | REQUIRES MANUAL ACTION: 0 of 20 checked | `REMAINING_MANUAL_WORK.md` |
| Real ambulance routing and dispatch | DISABLED FOR SAFETY | `REAL_DATA_COMPLIANCE.md` |
| Simulation, traffic lights in the normal start | removed | `REAL_DATA_AUDIT.md` |
| Government data import | WORKING AND VERIFIED with made-up files; switched off | `GOVERNMENT_DATA_REQUIREMENTS.md` |

## Faults found and mended

| | Fault | Now |
|---|---|---|
| 1 | Ambulances, beds and patients on the normal pages were made up | live operation holds only what people enter |
| 2 | Transfers lived in a file beside the hospital database | both in PostgreSQL, with a way back |
| 3 | A report vanished from the map's list when its closure was confirmed | it stays, with who decided |
| 4 | The list on the map said "1 open" for a solved report | counts open ones only |
| 5 | The traffic colours lay over the chosen way | under it |
| 6 | Cesium's credit was hidden | visible |
| 7 | The Windows app asked a fixed address and could not sign in to another server | it asks the server it came from |
| 8 | The Windows app showed an empty window when the server was off | a waiting page that tries again |
| 9 | The phone app asked for patient names and documents and showed invented screens | rewritten for the real server |
| 10 | The account page of an operator asked an address that refuses operators | mended |
| 11 | A zero byte in an address gave error 500 on PostgreSQL | "not found", as before |
| 12 | A closed store opened its connection again by itself | it stays closed |
| 13 | The privacy tests looked only into the old SQLite file | they read the PostgreSQL tables too, and nothing private is left there |
| 14 | Columns covered the map on smaller laptops and sideways phones | `UI_UX_REVIEW.md` |

## Known limits

- Times are for cars. No time was compared with a drive.
- Own arrival times rest on assumed speeds and say so.
- Only one Monday, from noon to 15:00, was measured.
