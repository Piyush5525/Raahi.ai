# Comparing routes

28 December 2026. For the owner.

## Why Google, Mapbox and RAAHI differ

Seen earlier for the same two hospitals: Google 20 min and 6.1 km, Mapbox 20 min and 5.2 km, RAAHI 15 min and 5.6 km. None of these numbers is written into the program.

**No new questions were sent to Google or Mapbox**, because of the zero-cost rule. So this explanation comes from the code and from RAAHI's own engine, not from a new comparison:

1. **RAAHI is faster on paper because it does not know the traffic.** It uses an assumed speed for each kind of road. The screen now says this next to the time, and gives a range.
2. **The routes are different roads.** Distances of 5.2, 5.4, 5.6 and 6.1 km belong to different routes.
3. **The ends may differ.** Each engine moves the hospital's point to the nearest road by its own rule. No entrance is confirmed, so none of them is "the right one".
4. **Google and Mapbox count traffic in their own way** and do not publish how.

Which one is closest to reality is not known. Only real drives can show it: `FIELD_VALIDATION_GUIDE.md`.

## What was repaired

| Fault | Now |
|---|---|
| RAAHI's routes were in the order 15, 18, 16 min | sorted by time, then by distance |
| "Fastest" could be read as a promise | "Fastest estimated route" and "Shortest distance". Nothing is called safe or guaranteed |
| A closed route could stand first | routes over a road that an operator closed are last, with a red label |

Each route shows duration, distance, traffic delay (or "Not included"), known incidents, provider, time of calculation, and that the entrances are not verified. Google's routes stay on the Google map and Mapbox's on the Mapbox map.

## Checked today, with RAAHI's own engine

Medanta to Fortis: 15 min 5.6 km, 16 min 5.4 km, 18 min 6.8 km, in this order, on desktop and phone sizes. The times are estimates without traffic.
