# Traffic in Gurugram: what really answers

28 December 2026, a Monday, 14:16 and 14:20. For the owner. Real requests, for ordinary cars.

**Result:** Google and Mapbox both answered for all 20 directions between the five hospitals. Mappls answered too, but refused this computer earlier the same day. "100% coverage" is not true: on the quickest ways between the hospitals, Mapbox knows the traffic on about a third of the length.

| Provider | Answered | Knows the traffic on | Other ways offered |
|---|---|---|---|
| Google Routes | 20 of 20, twice | Google does not say | 18 of 20 |
| Mapbox | 20 of 20, twice | lowest 0%, middle 31 to 32%, highest 79% of the way | 13, then 12 of 20 |
| Mapbox, main roads | 12 of 12, twice | lowest 23%, middle 70 to 71%, highest 99% | 8 of 12 |
| Mappls | one pair with and without traffic, one table of 20 pairs | Mappls does not say | none: it adds delay to one fixed way |
| TomTom | not used | its terms do not allow this use | |

## Main roads (Mapbox, share of the way with known traffic)

| Road | First run | Second run |
|---|---|---|
| NH 48, Kherki Daula to Sirhaul, both directions | 97%, 93% | 89%, 94% |
| NH 48, Rajiv Chowk to IFFCO Chowk | 61%, 69% | 60%, 68% |
| Golf Course Road | 99%, 98% | 99%, 98% |
| Sohna Road | 60%, 62% | 55%, 58% |
| Cyber City | 94%, 73% | 78%, 73% |
| Millennium City Centre to IFFCO Chowk | 25%, 23% | 25%, 23% |

Busy main roads are well known, the smaller roads near the hospitals are not. How the share is worked out is in `TRAFFIC_COVERAGE_VALIDATION.md`.

## Not known

- Whether the times are right. Nobody drove these ways with a clock.
- The rush hours. Both runs were in the early afternoon. Run `dev.ps1 peak` between 9:00 and 11:00 and between 18:00 and 20:00 (about 55 requests, 3 minutes).
