# What RAAHI says about traffic

28 December 2026. For the owner and the frontend developer.

**Now:** zero-cost mode is on, so no traffic is asked for and every screen says **Live traffic unavailable**. The rest of this page describes what the screens say if you approve a traffic service later.

## Seven things that were mixed up, and are now apart

| | Where it is shown | What it means |
|---|---|---|
| Traffic-aware ETA | label on the route list | the company says that its travel time takes traffic into account |
| When the traffic was observed | "Traffic observed", in the details | Google and Mapbox do not publish it, and the screen says so |
| Congestion detail of a route | "Congestion detail: 85% of route" | the share of the route's length for which the company publishes a congestion level |
| Colours on the map | "Map colour coverage" | the share of the main roads in view that have a colour. Another number, from another source |
| Usual time from the past | "Usual duration, from past traffic" | Mapbox's typical time for this hour. Not live |
| Not known | "Coverage unknown", "Not known" | never written as 0 and never shown as a clear road |
| Calculated at | under the title | when the company answered. Not when it saw the traffic |

## Faults found and repaired

- **86% and 15% for one route.** The screen and the server each rounded, so the two parts made 101%. Now the server rounds once and the other part is what is left of 100. A test goes through 1,001 values.
- **"No traffic information" sounded as if the travel time ignored traffic.** It only means that no congestion level is published for some parts. The text now says so.
- **A share was shown where none could be measured.** If the company sends no lengths or no levels, it is now "Coverage unknown".
- Missing detail has a neutral or yellow label. No confidence score was invented.

## Limits

These texts were tested with made-up answers in the companies' format, not with new real answers, because of the zero-cost rule.
