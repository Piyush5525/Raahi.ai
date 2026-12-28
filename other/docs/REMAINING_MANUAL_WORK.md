# What only a person can do

28 December 2026. For the owner. Most important first. Keys and permissions are in `MANUAL_REQUIREMENTS.md`.

| | What | Why |
|---|---|---|
| 1 | **Visit or call the five hospitals**: entry gate, exit gate, emergency drop-off, approach road, height limit, hours. Then sign in as `operator`, Routes and traffic, choose the hospital, "Record a check of the entrances" | 0 of 20 are checked. Until then no gate is used and ambulance routing stays off |
| 2 | In the same form, confirm the outline of each hospital's grounds | without it RAAHI cannot see that an ambulance has arrived |
| 3 | **Try a real Android phone** over the USB cable, as a passenger (`GPS_TRACKING_STATUS.md`) | positions were tested only in a browser |
| 4 | **Permissions** of the map companies and GMDA | without them this stays a prototype for trying out |
| 5 | Limits on the keys, and Mappls' address list | cost and safety |
| 6 | Run `dev.ps1 peak` on a weekday between 9:00 and 11:00 and between 18:00 and 20:00 | only the early afternoon was measured |
| 7 | Drive a few ways with a clock and compare the times | nobody knows yet how right they are |
| 8 | Ask the hospitals who will say what they can take, and how often | it counts for 6 hours only |
| 9 | **Free space on drive C:** (about 7 GB left) | Docker and Windows need room |
| 10 | Tell your friend what changed in the screens and the phone app (`UI_UX_REVIEW.md`, `MOBILE_APP_STATUS.md`, `frontend/handoff/CHANGELOG.md`) before they go on | otherwise two people change the same files |
| 11 | Install the Windows app once from the installer | it was built, not installed |
| 12 | Let a lawyer check the patient data rules in India, and an outside tester the security | before a real patient |
| 13 | Let a person who speaks Hindi read `hindi_review.md` | the new screens are in English only |
| 14 | Say when this may be pushed to GitHub | nothing was pushed |

## Not done, and why

- Public warnings for road users: they stay simulated and only in the demo.
- Reading a doctor's note with AI is only in the older screens.
- Real speeds: our own arrival times rest on assumed speeds.
