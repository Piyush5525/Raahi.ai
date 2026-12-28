# Google Maps in RAAHI

> Switched off by zero-cost mode since 28 December 2026: [ZERO_COST_AUDIT.md](ZERO_COST_AUDIT.md). The text below holds when you approve the service.

28 December 2026. For the owner and developers.

**Result:** the Google map, its traffic layer and Google Routes work in Gurugram, for trying out only. Google's terms exclude use for emergency response, so this must not guide a real ambulance.

| Part | Data | Address | Kind | New | Status |
|---|---|---|---|---|---|
| Map, 2D and tilted | Google Maps JavaScript API | from Google, in the browser | fixed map | by Google | WORKING AND VERIFIED |
| Traffic colours | Google TrafficLayer | the same | live, coloured by Google. Google gives no time, so none is shown | by Google | WORKING AND VERIFIED |
| Ways and times | Google Routes, `TRAFFIC_AWARE` | `POST /v1/routes/plan` | live estimate | when a person asks | WORKING AND VERIFIED: 20 of 20 directions |
| Own marks: hospitals, ambulances, checked closures | RAAHI | `/v1/hospitals`, `/v1/roads/status` | see `REAL_DATA_AUDIT.md` | 15 s | WORKING AND VERIFIED |

## Two keys

| Key | In | Where it is used |
|---|---|---|
| `VITE_GOOGLE_MAPS_API_KEY` | `.env` in the main folder | browser. The server gives it only to people who are signed in |
| `Google_Routes_API` | the same | server only, never sent to a browser |

The browser key works from `127.0.0.1:8000`, `localhost:8000` and `localhost:5173`. Elsewhere Google refuses it; the page then says so and offers another map.

## Rules kept

- Google's ways and traffic appear on the Google map only. Nothing is stored, and colours are not read out.
- When Google fails, no other provider takes its place without a word.
- Own limit: 10 requests a minute, 100 a day.

## Open

- A Google Map ID of your own (free, in the Google console) gives real 3D buildings and own colours. Without it the "3D" is a tilted map.
- Terms: [Acceptable use](https://cloud.google.com/maps-platform/terms/other/universal-aup). Ask Google in writing before any use with real ambulances.
