# What the outside services may cost

> **Since 29 December 2026 the owner has these services switched on.** Zero-cost mode can be switched on again by deleting `RAAHI_ZERO_COST` and `RAAHI_APPROVED_PROVIDERS` in `backend/.env`.

28 December 2026. For the owner. Nothing was bought and no paid plan was switched on.

**Result:** with our own limits, the counted requests stay inside the free amounts. Google is the one to watch, because it charges by itself when the free amount is used up.

| Service | Free each month | Our own limit | Most in a month | Price after that |
|---|---|---|---|---|
| Google Routes with traffic (Compute Routes Pro) | 5,000 | 10 a minute, 100 a day | 3,100 | about $10 for 1,000 |
| Google map shown | 10,000 | 10 a minute, 200 a day | 6,200 | about $7 for 1,000 |
| Mapbox Directions | 100,000 | 20 a minute, 500 a day | 15,500 | see Mapbox |
| Mapbox map shown | 50,000, by a third party's page | 10 a minute, 300 a day | 9,300 | see Mapbox |
| Mappls | by your account | 10 a minute, 150 a day | 4,650 | not known to us; look in the Mappls console |
| Cesium ion | free plan, not for commercial use | 50 openings a day | 1,550 | |
| TomTom | not used | 0 | 0 | |

The limits of the server count per provider and live in `backend/config/gurugram.yaml`. The count is kept in Redis, so a restart does not begin again. A new day begins at 05:30 Indian time.

## When a request is made

- A way is asked for when a person opens the routes page, chooses other hospitals or presses the button. Nothing asks in the background.
- Opening the Google or Mapbox map counts as one map each time.
- One run of `dev.ps1 peak` makes about 55 requests: 20 to Google, 32 to Mapbox, 3 to Mappls.

## Do this

1. In the Google console set a daily limit for the Routes API (100) and for Maps JavaScript (300), and a budget warning. Only you can do it.
2. Look at the use in the Mapbox and Mappls consoles once a month.

Prices are from search results of the companies' price pages, read on 28 December 2026. Prices for India can differ. Check them before you decide: [Google](https://developers.google.com/maps/billing-and-pricing/pricing), [Mapbox](https://www.mapbox.com/pricing/).
