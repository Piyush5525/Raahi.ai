# Zero-cost audit

> **Switched off by the owner on 29 December 2026.** Google, Mapbox, Mappls and Cesium ion are asked again. Our own daily limits apply: see [API_COST_REPORT.md](API_COST_REPORT.md). The mode itself still exists: without the two lines in `backend/.env` it is on. The page below describes it.

28 December 2026. For the owner.

**Result:** RAAHI cannot send a request to a service that could charge you. This zero-cost mode is on by itself, even when `.env` says nothing about it and every key is there. Your keys and the code for each service were kept.

## What was switched off

| Service | What could cost money | What you lose now | How it is stopped |
|---|---|---|---|
| Google Maps (map in the browser) | each time the map opens | Google map and its traffic colours | the key is not given to the browser; the map cannot be chosen |
| Google Routes | each route asked | Google times with traffic | the server refuses to ask |
| Mapbox (map, traffic colours, place search) | each map load, each phone user, each search | Mapbox map, traffic, 3D buildings | the token is no longer in the web pages, nor given out; the phone app is built without it |
| Mapbox Directions | each route asked | times with traffic, traffic along a route | the server refuses to ask |
| Mappls | each question over the plan | travel time with and without traffic | the server refuses to ask; the card is hidden |
| Cesium ion | use over the plan, and commercial use | ground heights, aerial pictures and buildings in 3D | the token is not given out; the 3D map shows our own roads on flat ground |
| TomTom | each question over the plan | nothing: it was never shown, because its terms need an agreement | the server refuses to ask; the regular questions cannot start |
| HERE | nothing now | nothing: no code uses it | listed so that it stays off |

Prices that were read earlier are in `API_COST_REPORT.md`. No free allowance, credit or billing alert is relied on any more.

## What still works, at no cost

The city map and 3D view with OpenStreetMap roads from this computer, routes from RAAHI's own engine, hospitals, transfers, road reports and closures, GPS of real devices, and the records in PostgreSQL. The screens say **Live traffic unavailable**. No traffic is made up in its place, and the route times use assumed speeds.

The map is drawn by RAAHI's own small code from the OpenStreetMap roads, so MapLibre was not added to the new screens. The older V1 page still uses MapLibre.

## Four locks, one behind the other

1. **Server:** every question to a service passes one gate. It opens only for a service that you approved.
2. **Keys:** the browser gets a key or token only for an approved service.
3. **Browser rules:** the pages tell the browser to load only from RAAHI's own server. A mistake in a page would be stopped by the browser itself. This was tried: a page that was told to use Mapbox was blocked.
4. **Tests:** automatic tests cannot reach any address outside this computer.

## Repeated and automatic requests

| Request | Before | Now |
|---|---|---|
| Mapbox map when a page opens | yes, it was the first map | no: OpenStreetMap from this computer is the first map |
| Traffic colours again every few minutes | yes, on Mapbox and Google | no |
| New route when a road report changes | could ask Google or Mapbox | asks our own engine only |
| TomTom incidents every 2 minutes | off, could be switched on | cannot start |
| "Check now" under Data sources | one real question | refused, and the button is gone |
| `dev.ps1 verify` and `peak` | about 12 and 55 real questions | ask nothing and say so |

## Free outside addresses that remain, only by hand

| Address | When | Cost |
|---|---|---|
| Overpass (OpenStreetMap) | only `dev.ps1 map`, which makes the road map again | free, no account |
| Delhi buses (`delhi.transportstack.in`) | only the bus recorder, which is stopped | free key |
| GMDA maps | only by hand, and off until you have a permission | free |
| Package downloads (npm, pip, Docker) | only when you install | free |

The older 3D page (`/gurugram/`, demo only) contains Cesium's own trial token, which comes with their program. The server's browser rules block it. They do not apply if your friend runs that older page with its own development server.

## Proof

| Check | Result |
|---|---|
| All pages, all six roles, a whole transfer, closures and all screen sizes in a real browser | about 900 requests, all to this computer; 0 to anybody else |
| Connections of the server during this | 0 to addresses outside this computer |
| A page that was told by a trick that Mapbox is approved | the browser blocked the request; the page showed our own map and said so |
| 14 automatic tests in `backend/tests/test_zero_cost.py`, with all keys set | nothing is asked; one switch alone is not enough; no key reaches the browser; an approved service still works (with made-up answers) |
| The built web pages | contain no Mapbox or Google key |
| The phone app's settings | no Mapbox token. Not checked on a phone |

What this does not show: what your accounts were charged before today. Only the companies' own pages show that.

## What you should do yourself

1. Open the billing page of **Google Cloud**, **Mapbox**, **Mappls**, **Cesium ion**, **TomTom** and **HERE**. Look at the use in December, and whether a payment method is stored. RAAHI did ask Google, Mapbox, Mappls, TomTom and Cesium during tests before this rule, so some use will be there.
2. In Google Cloud, the surest stop is to remove the billing account from the project, or to switch off the "Maps JavaScript API" and the "Routes API". A budget alert only sends a message; it does not stop anything.
3. If a key was ever shown to somebody else, delete it at the company. RAAHI cannot stop another program from using it.

I did not open any of these accounts, buy anything or change a plan.

## Switching one service on later

Do this only after you read its price and conditions. Both lines are needed, in `backend/.env`:

```
RAAHI_ZERO_COST=false
RAAHI_APPROVED_PROVIDERS=mapbox
```

Names: `google_maps`, `google`, `mapbox`, `mappls`, `cesium`, `tomtom`; several with commas. Restart the server. For the phone app write the same two lines in `frontend/apps/.env` and build it again. To go back, delete the lines.
