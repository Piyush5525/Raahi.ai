# Ways that count traffic: test results

28 December 2026, a Monday, 14:16 (second run 14:20). For the owner. Minutes for ordinary cars, not ambulances. All ways are previews.

**Result:** Google and Mapbox choose their ways with live traffic. Mappls does not: it adds a delay to one fixed way. In 8 of 20 directions with Google the quickest way was not the shortest, so traffic and road type really matter in the choice.

## All 20 directions, first run

"Calm" is the provider's own time without traffic (Google) or its usual time (Mapbox). The two can choose different ways, so do not compare them line by line.

| From | To | Google, traffic | Google, calm | km | Mapbox, traffic | Mapbox, calm | km | Mapbox knows |
|---|---|---|---|---|---|---|---|---|
| H001 | H002 | 19.3 | 19.1 | 6.2 | 19.8 | 16.1 | 5.2 | 63% |
| H001 | H003 | 19.3 | 17.0 | 5.1 | 18.6 | 16.2 | 5.1 | 52% |
| H001 | H004 | 16.4 | 17.6 | 8.2 | 17.6 | 15.9 | 8.1 | 79% |
| H001 | H005 | 26.0 | 24.2 | 10.2 | 29.5 | 24.1 | 10.9 | 62% |
| H002 | H001 | 17.0 | 16.8 | 8.2 | 18.7 | 16.0 | 5.0 | 17% |
| H002 | H003 | 14.6 | 13.5 | 4.4 | 15.0 | 13.2 | 4.4 | 34% |
| H002 | H004 | 8.3 | 7.2 | 1.6 | 10.9 | 8.8 | 3.2 | 66% |
| H002 | H005 | 14.6 | 11.3 | 2.9 | 17.4 | 13.2 | 3.9 | 8% |
| H003 | H001 | 25.2 | 15.2 | 4.7 | 16.6 | 17.7 | 4.9 | 27% |
| H003 | H002 | 14.8 | 13.2 | 4.2 | 14.2 | 12.5 | 4.2 | 15% |
| H003 | H004 | 17.7 | 15.4 | 5.1 | 17.1 | 13.9 | 5.2 | 22% |
| H003 | H005 | 16.2 | 14.6 | 4.2 | 19.8 | 15.5 | 4.9 | 0% |
| H004 | H001 | 16.4 | 15.3 | 7.3 | 19.1 | 16.5 | 5.5 | 16% |
| H004 | H002 | 5.5 | 4.8 | 0.9 | 5.6 | 4.1 | 1.0 | 49% |
| H004 | H003 | 17.8 | 15.2 | 4.9 | 15.4 | 12.3 | 4.5 | 50% |
| H004 | H005 | 12.7 | 8.3 | 2.7 | 13.1 | 8.7 | 2.9 | 13% |
| H005 | H001 | 28.8 | 27.2 | 13.3 | 31.7 | 25.2 | 8.4 | 30% |
| H005 | H002 | 15.6 | 15.0 | 4.5 | 16.3 | 13.0 | 4.3 | 19% |
| H005 | H003 | 20.0 | 18.9 | 7.1 | 20.5 | 16.4 | 5.5 | 38% |
| H005 | H004 | 17.3 | 16.6 | 6.1 | 18.9 | 14.8 | 6.2 | 64% |

H001 Medanta, H002 Fortis, H003 Artemis, H004 Max, H005 Paras.

Mappls, Medanta to Fortis: 713 s without traffic, 1,134 s with traffic (second run 1,107 s). The two answers are for the same way, so the delay of about 7 minutes is shown.

## How the page behaves

| Rule | Status |
|---|---|
| Google ways only on the Google map, Mapbox ways only on the Mapbox map | WORKING AND VERIFIED |
| "Least time now" is written only on a way whose provider counted traffic | WORKING AND VERIFIED |
| No way is called safest | WORKING AND VERIFIED |
| When a provider fails, the reason is shown. Our own map is offered as "without live traffic", never as if it were live | WORKING AND VERIFIED |
| A way older than 5 minutes is marked old; a person asks again | WORKING AND VERIFIED |
| A better way is advice. Nothing is sent to a driver by itself | WORKING AND VERIFIED |
| A closure confirmed by an operator or the authority: own map goes around it; Google and Mapbox ways through it are marked "blocked" | WORKING AND VERIFIED |
| A report that nobody checked changes no way | WORKING AND VERIFIED |
| Traffic as a weight in our own route engine | NOT IMPLEMENTED: the providers' terms do not allow their data to be used there |
| Real ambulance guidance by these ways | DISABLED FOR SAFETY |

## Limits

- A provider's time is for a car in normal traffic. An ambulance may be faster or slower.
- Nobody compared a time with a real drive.
- The destination is the middle of the hospital grounds, not an entrance, because no entrance is checked.
