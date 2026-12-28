# Accidents and closures: who can tell us

28 December 2026. For the owner.

**Result:** no provider that we may use gives a list of accidents or closures in Gurugram. The only source is what RAAHI's own users report and an operator checks. The page says so.

| Source | Status | Why |
|---|---|---|
| Reports in RAAHI, checked by an operator or the authority | WORKING AND VERIFIED | report, check, closure and reopening were tested in the browser |
| TomTom incidents | DISABLED FOR SAFETY | the key works, but the terms exclude live navigation and health-critical use without written permission (`tomtom_terms.md`) |
| Google | NOT IMPLEMENTED | Google Routes has no list of incidents. The marks on its map may not be read out |
| Mapbox | PARTIALLY WORKING | Mapbox can name events along a way that it returns. They are shown as "from Mapbox" if there are any. None came in our tests, so this was never seen with real data |
| Mappls | BLOCKED BY EXTERNAL PROVIDER | this account has no incident service. `getEvents` was not assumed to mean road accidents |
| Gurugram Traffic Police, GMDA | NOT IMPLEMENTED | no public feed was found. Traffic helpline 1095, control room 0124-2386000 |

## The states of a report

not checked → confirmed, or refused → closed (whole road, or one direction) → open again, confirmed.

- A report that nobody checked is shown as such and changes no way.
- Only an operator or the authority can close or open a road, and the page shows which of them did.
- Slow traffic never becomes a report by itself.
- Reports from RAAHI and from a provider are kept apart and carry their source.

## To get more

Ask the Traffic Police or GMDA for a feed in writing, or TomTom for permission. The place in the code for another source is `backend/src/v1/sources.py`.
