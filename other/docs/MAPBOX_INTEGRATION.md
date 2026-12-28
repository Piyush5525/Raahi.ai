# Mapbox in RAAHI

> Switched off by zero-cost mode since 28 December 2026: [ZERO_COST_AUDIT.md](ZERO_COST_AUDIT.md). The text below holds when you approve the service.

28 December 2026. For the owner and developers. The first look at its traffic and its licence is in `MAPBOX_TRAFFIC_REPORT.md`.

**Result:** the Mapbox map, traffic colours and traffic-aware ways work in Gurugram. Free use covers trying out only.

| Part | Data | Address | Kind | New | Status |
|---|---|---|---|---|---|
| Map, 2D and 3D buildings | Mapbox | from Mapbox, in the browser | fixed map | by Mapbox | WORKING AND VERIFIED |
| Traffic colours | Mapbox Traffic | the same | live or usual, as Mapbox estimates it | about 8 minutes at Mapbox; asked again after 90 s | WORKING AND VERIFIED |
| Ways and times | Directions, `driving-traffic` | `POST /v1/routes/plan` | live estimate | when a person asks | WORKING AND VERIFIED: 20 of 20 directions |
| Traffic known on the way | worked out from the answer | the same | live | with the way | WORKING AND VERIFIED: 0% to 79% between the hospitals |
| Way around a checked closure | Directions with excluded points | the same | live | with the way | WORKING AND VERIFIED |
| Events named by Mapbox on a way | Directions | the same | live | with the way | IMPLEMENTED BUT UNVERIFIED: none came in our tests |

A road without colour is called "no information", never clear. Mapbox data stays on the Mapbox map and is not stored.

The key is a public one (`pk.`); the pages refuse a secret one (`sk.`). Own limit: 20 requests a minute, 500 a day.

**Open:** limit the key to your own addresses, and ask Mapbox for the right licence before real use. The driver page has no Mapbox map, because use in vehicles needs a licence of its own.
