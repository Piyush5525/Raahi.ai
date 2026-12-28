# Mappls (MapmyIndia) in RAAHI

> Switched off by zero-cost mode since 28 December 2026: [ZERO_COST_AUDIT.md](ZERO_COST_AUDIT.md). The text below holds when you approve the service.

28 December 2026. For the owner and developers. Real requests; the key was never printed.

**Result:** Mappls gives a useful second opinion on the delay between two hospitals. It does not choose a way by traffic, and it sometimes refuses this computer.

| Service | Answer | Used for | Status |
|---|---|---|---|
| `route_adv` | time without traffic | comparison | WORKING AND VERIFIED, not always (see below) |
| `route_eta` | the same default way with traffic added | delay | WORKING AND VERIFIED, not always |
| `distance_matrix` | table of all 20 directions | check command | WORKING AND VERIFIED |
| `distance_matrix_eta` | 401 | nothing | BLOCKED BY EXTERNAL PROVIDER |
| `distance_matrix_traffic`, `routev2`, `route_traffic` | "Api access denied" | nothing | BLOCKED BY EXTERNAL PROVIDER: not part of this account |
| `snapToRoad` | the nearest mapped road | how far a real GPS place is from a road, when the ambulance service or operator asks | IMPLEMENTED BUT UNVERIFIED: never tried with a real drive |
| Incidents | none in this account | nothing | NOT IMPLEMENTED |

**Test, Medanta to Fortis:** 713 s calm, 1,134 s with traffic at 14:16, 1,107 s at 14:20.

## Rules kept

- A delay is shown only when both answers are for the same way (length within 3%). If not, the page says why there is none.
- Mappls' delay is never used to choose a way, because Mappls itself does not do so.
- No line from Mappls is drawn on another company's map. The page shows numbers with the name "Mappls".
- The key stays on the server. For `snapToRoad` only places are sent: no name, number or time.
- Own limit: 10 requests a minute, 150 a day.

## The refusals

Earlier the same day the same requests were refused with 401, "IP/Domain validation failed". The likely reason: Mappls accepts only addresses written in its console, and a home connection changes its address.

**To do:** in the Mappls console, add the public address of this computer to the allowed list of the key. `route_traffic` is only worth asking for if you want traffic along the way instead of one delay.
