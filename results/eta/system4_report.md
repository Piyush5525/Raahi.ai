# System 4: usual BUS speeds, real data

Bus speeds worked out from positions. Not car or ambulance speeds.

Hours used (UTC): 2026-12-23T01h, 2026-12-23T02h. Each covers from 5 minutes before the hour to 5 minutes before its end; a partly recorded hour counts only what was recorded.

## Matching

- bus fixes: 48345; in trips of 3+ fixes: 45786 (94.7%)
- steps (fix to next fix) in trips: 43111; matched: 28282 (**match rate 65.6%**)

| why a step was not matched | steps | share of all steps |
|---|---|---|
| road or direction unclear | 8941 | 20.7% |
| flyover / tunnel or road below unclear | 3289 | 7.6% |
| no road within range | 1374 | 3.2% |
| more than one route between fixes | 914 | 2.1% |
| no connected path between fixes | 311 | 0.7% |

Trip cuts and dropped fixes: too short 826, split: long gap 1453, stale fix dropped 1472, split: trip changed 361, split: impossible jump 30

## Coverage

- links: 11033 (median length 131 m; 1983 are 300-500 m, 8838 shorter)
- link traversals timed: 7867
- links with any data: 1058 (9.6% of links, 13.7% of length)
- link + 15 minute cells with data: 3224; with 5+ buses: 411 (12.7%)
- links with 5+ buses in at least one 15 minutes: 209
- usual-speed cells (link + time of day, all days) with 5+ bus-days: 411 of 3224

## Stops

- traversals with likely stop time: 536 (6.8%); 40 of them beside a traffic signal, where stop and signal waiting cannot be told apart
- median over 5+ bus cells: 26.0 km/h with stop time, 26.7 km/h without

## Example links at different times (IST)

| link | road | length m | 15 min from | bus speed km/h (p25-p75) | without stop time | buses | note |
|---|---|---|---|---|---|---|---|
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 07:00 | 28.0 (26.8-28.9) | 28.0 | 6 |  |
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 07:15 | 24.8 (24.4-27.5) | 24.8 | 5 |  |
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 07:30 | 27.0 (22.6-31.5) | 27.0 | 16 |  |
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 07:45 | 24.1 (23.0-28.1) | 24.1 | 19 |  |
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 08:00 | 23.8 (22.4-25.9) | 23.8 | 12 |  |
| 6775 | Mahatma Gandhi Marg | 209 | 23 Dec 08:15 | 27.0 (24.4-28.3) | 27.0 | 16 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 07:00 | 20.0 (18.1-23.8) | 20.0 | 11 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 07:15 | 21.3 (18.7-23.6) | 21.3 | 5 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 07:30 | 19.4 (18.5-22.2) | 19.4 | 8 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 07:45 | 21.6 (20.3-24.3) | 21.6 | 6 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 08:00 | 20.4 (17.6-27.7) | 20.4 | 6 |  |
| 8408 | Captain Gaur Marg | 164 | 23 Dec 08:15 | 18.4 (14.0-25.5) | 18.4 | 7 |  |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 07:00 | 23.0 (21.9-23.0) | 28.3 | 5 |  |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 07:15 | 23.8 (21.2-28.0) | 24.6 | 4 | low data |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 07:30 | 24.4 (22.1-28.8) | 25.1 | 16 |  |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 07:45 | 18.9 (17.1-21.1) | 20.6 | 11 |  |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 08:00 | 22.2 (19.0-24.3) | 23.2 | 15 |  |
| 6776 | Mahatma Gandhi Marg | 341 | 23 Dec 08:15 | 23.1 (20.0-24.6) | 24.6 | 9 |  |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 07:00 | 27.4 (25.6-32.5) | 27.4 | 5 |  |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 07:15 | 31.5 (31.3-31.8) | 31.5 | 2 | low data |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 07:30 | 31.1 (29.0-34.4) | 31.1 | 14 |  |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 07:45 | 30.8 (28.6-32.8) | 30.8 | 13 |  |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 08:00 | 30.4 (27.7-33.8) | 30.4 | 13 |  |
| 494 | Ashram Railway Flyover | 24 | 23 Dec 08:15 | 31.8 (24.0-36.4) | 31.8 | 9 |  |
