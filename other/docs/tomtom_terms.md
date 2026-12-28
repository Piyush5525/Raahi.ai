# TomTom live traffic: tested, not shown to users

Read on 2026-12-23: https://docs.tomtom.com/legal/terms-and-conditions (the text loads only in a browser).

**Now (28 December 2026):** a few test requests were made to see if the key and the area work (see
`DEPENDENCY_STATUS.md`). The answers were looked at and not stored. The app does not show TomTom data, does not
ask for it by itself, and does not use it to choose a road. Two settings keep it so: `TOMTOM_DISPLAY_APPROVED=false`
and `TOMTOM_POLLING=false`. Change them only after TomTom has agreed in writing.

| Clause | What it says | Why it matters here |
|---|---|---|
| 2.1 | The Maps API licence excludes "Navigation Functionality" (real-time turn-by-turn directions that may change the route) unless a separate written agreement and subscription plan exist. | The driver app does exactly this. |
| 11.6.9 | No use "in any high-risk systems, devices, products or services that are critical to the health and safety or security of people and property". | Ambulance routing. |
| 2.2 | The free licence is for "internal evaluation and testing" only. | A student prototype's own testing may fall under this; 2.1 and 11.6.9 still apply. |
| 11.4 | Results may be cached only as their cache headers allow. | |
| 11.6.1 | No derived database made from the content with other data. | Matching onto OpenStreetMap roads and keeping it. |

Free allowance seen on https://docs.tomtom.com/pricing: 200,000 traffic tiles a month, no credit card.

To use it, ask TomTom for written permission naming: ambulance routing research, turn-by-turn guidance,
matching flow onto OpenStreetMap roads.
