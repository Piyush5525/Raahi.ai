# Security check

28 December 2026. For the owner and developers. A check by the program's builder, not by an outside tester.

**Result:** no key was found in the pages or in Git, every service listens on this computer only, and the server checks the role at every request. Two things need you: limits on the browser keys, and an outside test before real use.

| Area | Found | Status |
|---|---|---|
| Keys in Git | `.env` files are ignored; only `.env.example` files with empty values are in Git. All 887 files that Git would keep were compared with the real keys: no match | WORKING AND VERIFIED |
| Keys in the pages | only the Mapbox public key and, after sign-in, the Google browser key and the Cesium key. The Google Routes, Mappls and TomTom keys stay on the server | WORKING AND VERIFIED |
| Keys in errors and logs | addresses are cleaned before they are written | WORKING AND VERIFIED |
| Reachable from | 127.0.0.1 only: server 8000, PostgreSQL 5432, Redis 6379, OSRM 5000 | WORKING AND VERIFIED |
| Sign-in | six roles; tokens run out after 12 hours; wrong passwords are limited | WORKING AND VERIFIED |
| Rights | checked at the server. A driver who tries to close a road gets 403, without sign-in 401 | WORKING AND VERIFIED |
| Two people change the same thing | the second gets 409 and sees the new state | WORKING AND VERIFIED |
| Page rules (Content Security Policy) | only the addresses that Mapbox, Google and Cesium need; no script written into the page, no eval | WORKING AND VERIFIED |
| Patients | no name, phone or address is asked for or kept; tracks are deleted when a transfer ends | WORKING AND VERIFIED |
| Desktop app | no program rights for the page; the window cannot leave the server's address; other servers only with https | WORKING AND VERIFIED |
| Government data | off; needs a licence or a written permission; the database refuses to let it change a way | WORKING AND VERIFIED |
| Python packages | no known fault (`pip-audit`) | WORKING AND VERIFIED |
| npm packages | 7 warnings (2 high, 5 medium), all in the phone app's tools (`expo`, `react-native-svg`). None is in the web page. The offered repair breaks the app, so it was not used | PARTIALLY WORKING |

## Open

1. Limit the Google browser key to your addresses and to the Maps JavaScript API, the Routes key to the Routes API, and the Mapbox and Cesium keys to your addresses.
2. The accounts are for trying out: 14 fixed ones with passwords in `backend/.env`. Real users need accounts of their own, a way to change passwords and a second factor.
3. Traffic inside this computer has no https. That is fine here and not anywhere else.
4. Have somebody else test it, and have a lawyer look at the patient data rules in India.
