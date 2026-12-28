# Where every value comes from

28 December 2026. For the owner and for whoever changes a screen. It covers the normal start of the server (live operation).

**Result:** in live operation no screen shows an invented value. What nobody knows is shown as "not known", never as zero.

## What was invented before, and what replaced it

| Before | Now |
|---|---|
| Ambulances moved along a route by themselves | A place appears only when a driver's phone sends one |
| Beds and equipment of each hospital were made up | The hospital says what it can take. It counts for 6 hours, then it is "not known" |
| Made-up patients to choose from | Staff type a patient code, an age group and the needs. No name, phone or address |
| Made-up ambulances AMB-01 and so on | The ambulance service registers its own |
| "Simulation" page with traffic lights | Only on the development server (`dev.ps1 demo`), which has a database of its own |
| Arrival times from assumed speeds, without a word about it | Marked "our own estimate, without live traffic" |
| Public alert "sent" | Refused with 403. Nothing is sent |

The demo addresses `/api/demo/*`, `/v1/simulation/*` and `POST /trips*` answer 403 in live operation, whatever screen asks.

## Every value on the screens

| Value | Source | Address | Kind | New every | If missing |
|---|---|---|---|---|---|
| Transfers and their steps | staff, PostgreSQL | `/api/cases` and WebSocket | live | at once; 15 s as a backup | "No transfers yet" |
| Place of an ambulance | the driver's phone | `POST /api/cases/{id}/position`, `/v1/driver/location` | live; "old" after 30 s | about 5 s | "Place not known" |
| Arrival time in a transfer | own road map with assumed speeds, from the real place | in `/api/cases` | estimate | 10 s | no time |
| Ways and times on the Google map | Google Routes | `POST /v1/routes/plan` | live estimate by Google | when asked | "Google gave no way", with the reason |
| Ways and times on the Mapbox map | Mapbox Directions with traffic | `POST /v1/routes/plan` | live estimate by Mapbox | when asked | the same |
| Ways on the flat and Cesium maps | own road map | `/v1/routes/compare` | estimate, no traffic | when asked | "No open way" |
| Delay between two hospitals | Mappls | `/v1/routes/mappls` | live estimate by Mappls | when asked | the reason; no delay if the two ways differ |
| Colours of traffic | Google layer or Mapbox layer, each on its own map | the provider's own | live, seen by the provider | by the provider | no colour means "not known" |
| Accidents and closures | reports by RAAHI users | `/v1/roads/status` | live, with who decided | 15 s | "No reports" |
| Hospitals, places, outlines | the owner's files and OpenStreetMap | `/v1/hospitals` | fixed | at import | "Not checked" |
| Entrances | a check by a person | `/v1/hospitals/{id}/access/{kind}` | fixed, with date and source | when saved | "Not verified" |
| What a hospital can take | that hospital | `/v1/hospital/capacity` | live, 6 h | 60 s | "Not known, call them" |
| Numbers on the overview | counted in PostgreSQL | `/v1/overview` | live count | 10 s | "Not known", with the reason |
| State of each provider | the last real answer | `/v1/providers` | live | 30 s | "Not asked yet" |

Numbers never shown, because nobody measures them: lives saved, time saved, success rate, less traffic, ambulance performance, patient outcomes.

## Made-up data that is still in the source

- Tests use made-up records, each in a database that is made for the test and dropped after it.
- The development server (`dev.ps1 demo`) has made-up patients and ambulances. It shows a badge and never touches the real database.
- The drawing behind the sign-in form is a drawing, and says so.
