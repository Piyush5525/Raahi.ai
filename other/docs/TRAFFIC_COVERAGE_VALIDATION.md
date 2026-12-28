# What "traffic known" means

28 December 2026. For whoever reads the percentage on the screen.

**Result:** the percentage is honest, but it is a share of length, not a mark for being right.

| | |
|---|---|
| Counted | For a way from Mapbox: the metres with a traffic level, divided by all metres of that way |
| Not counted as known | Stretches that Mapbox calls "unknown". They are never shown as clear |
| On the map | Mapbox: main roads in view with a traffic colour near them. Small streets are left out, and the page says so |
| Google | No percentage. Google does not say where it has data, so the page says exactly that |
| Mappls | No percentage, for the same reason |
| Own road map | No traffic at all, and it says so |

An earlier report (`MAPBOX_TRAFFIC_REPORT.md`) found 90 to 100% at nine places. That counted main roads in view of the map. The new figure counts whole ways between hospitals, with their small roads. Both are right; they answer different questions.

When more than 30% of a way is not known, the page adds a warning. The 30% is our own choice (`backend/config/gurugram.yaml`).

Nothing asks a provider in the background to collect coverage. `dev.ps1 peak` is started by hand, prints its result and stores nothing.

**Status:** WORKING AND VERIFIED for the calculation. The correctness of the colours: REQUIRES MANUAL ACTION (compare a few roads by eye).
