# Mapbox live traffic in Gurugram

> Switched off by zero-cost mode since 28 December 2026: [ZERO_COST_AUDIT.md](ZERO_COST_AUDIT.md). The text below holds when you approve the service.

Checked on 28 December 2026, a Monday, from 12:38 to 12:41. For the owner of the project.

**Result:** the key works and Mapbox has real traffic for all nine places. It may be used now only for our own trying-out on this computer. Before anybody uses it for work, a contract with Mapbox is needed.

## The key

A public key (`pk.`), as it must be. Mapbox accepts it for the map and for traffic. The key itself was never printed. The pages refuse a secret key (`sk.`). No address limit was seen on the key: please add one (`REMAINING_MANUAL_WORK.md`).

## What was measured

At each place the map was opened in a real browser and compared with our own list of main roads (motorway to secondary) in view. "Known" is the share of those roads with traffic information within about 60 metres. The counts are pieces of road as drawn, without small streets.

| Place | Known | Moving well | Some | Heavy | Very heavy | Closed |
|---|---|---|---|---|---|---|
| NH-48 | 98% | 87 | 3 | 3 | 0 | 0 |
| Cyber City | 99% | 79 | 5 | 0 | 0 | 0 |
| IFFCO Chowk | 100% | 90 | 7 | 3 | 0 | 0 |
| Rajiv Chowk | 90% | 69 | 6 | 0 | 0 | 0 |
| Sohna Road | 100% | 96 | 6 | 0 | 0 | 0 |
| Golf Course Road | 98% | 90 | 10 | 7 | 2 | 0 |
| Sector 38 | 100% | 82 | 6 | 0 | 0 | 0 |
| Sector 44 | 100% | 89 | 6 | 3 | 0 | 0 |
| Sector 51 | 96% | 92 | 11 | 3 | 1 | 0 |

A first run half an hour earlier gave 91 to 100%.

**What this does not show:** whether the colours are right. Nobody compared them with the road. It is one midday; the evening rush was not measured. Parallel roads closer than 60 metres can make "known" a little too high. No closed road was in view, so the closed style is untested on real data.

## How it is shown

- Green, yellow, orange and red; closed roads are dashed. Each direction has its own line.
- No colour means no information. The page says so and gives the share. It never says that such a road is clear.
- Small streets get their colour only close by; the page says that too.
- States: live, loading, no information here, not available, off. When Mapbox fails, the page says that this does not mean clear roads. Tested by blocking the traffic address.
- Mapbox makes new data about every 8 minutes. The map asks again by itself when its copy runs out (90 seconds). "Check again" asks at once.
- Traffic is separate from every RAAHI route. No route uses it.

## Licence

From the Mapbox Product Terms (20 October 2026) and Terms of Service. This is a reading by a computer program, not legal advice.

| Rule | What it means here |
|---|---|
| Free use is for development, evaluation and demos only | trying it on this computer is fine; real work is not |
| Apps mainly for use in vehicles need another licence, even in development | the driver page has no Mapbox at all |
| Not where a failure could lead to death or injury | it must not guide an ambulance. It is for looking only |
| Traffic data without an order is for internal evaluation, and this can end at any time | nothing may depend on it |
| Logo and credits must stay | they are on the map |
| No storing, copying or tracing | nothing is stored, and screenshots stay on this computer |

Other companies: TomTom stays switched off (`tomtom_terms.md`), HERE is not used, and no Google route is drawn on these maps.
