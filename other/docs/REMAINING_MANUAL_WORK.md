# What only a person can do

28 December 2026. For the owner. Most important first.

| | What | Why |
|---|---|---|
| 1 | **Visit the five hospitals** and check the entry gate, exit gate, emergency drop-off and approach road. Sign in as `operator`, open "Routes and traffic", choose a hospital, "Check the entrances" | 0 of 20 are checked. Until then no gate may be used as an ambulance entrance, and ambulance routing stays off |
| 2 | **Write to Mapbox** and ask for the right licence: a hospital and traffic control product, with live traffic. Tell them about ambulances | free use is for trying out only (`MAPBOX_TRAFFIC_REPORT.md`) |
| 3 | **Limit the Mapbox key** in your Mapbox account to `http://127.0.0.1:8000` and `http://localhost:5173` | anybody who sees the page can read a public key |
| 4 | **Look at traffic between 18:00 and 20:00** and compare a few roads with what you see outside | only one midday was measured, and no colour was compared with a road |
| 5 | **Try a real phone** on a real road, with a passenger holding it | GPS was only simulated |
| 6 | **Free space on drive C:** | little is left. Docker and Windows need room |
| 7 | Tell your friend about `API_COMPATIBILITY.md`, before they go on with the phone app | the phone app still asks for patient names and documents, which the server refuses |
| 8 | Let a lawyer check patient data rules in India, and get permission from the traffic police | needed before a real patient |
| 9 | Let a person who speaks Hindi read the Hindi texts (`hindi_review.md`) | the new screens are in English only |
| 10 | Say when this may be pushed to GitHub | nothing of this work was pushed |

## Not done, and why

- **Phone and desktop apps** were not built or run. The task said no heavy native builds. The phone app passes the type check.
- **Public warnings** for road users are not in the new screens. They are only simulated, and stay in the older transfer screens (`/classic/`).
- **Reading a doctor's note with AI** is also only in the older screens.
- **Real speeds**: all times rest on assumed speeds. Measured trips in Gurugram would make them better.
