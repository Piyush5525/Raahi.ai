# What only a person can do

29 December 2026. For the owner. Most important first. Keys and permissions are in `MANUAL_REQUIREMENTS.md`.

| | What | Why |
|---|---|---|
| 1 | **Visit or call the five hospitals**: entry gate, exit gate, emergency drop-off, approach road, height limit, hours. Then sign in as `operator`, Routes and traffic, choose the hospital, "Record a check of the entrances" | 0 of 20 are checked. Until then no gate is used and ambulance routing stays off |
| 2 | In the same form, confirm the outline of each hospital's grounds | without it RAAHI cannot see that an ambulance has arrived |
| 3 | **Billing pages** of Google Cloud, Mapbox, Mappls, Cesium ion, TomTom and HERE: look at the use in December and at stored payment methods. In Google Cloud remove the billing account or switch off the Maps and Routes services (`ZERO_COST_AUDIT.md`) | RAAHI asks nothing any more, but it cannot see your accounts |
| 4 | **Try a real Android phone** over the USB cable: Test A in `PHONE_TESTING_GUIDE.md`, 15 minutes | positions were tested only in a browser |
| 5 | **At least 10 test journeys** without a patient (`FIELD_VALIDATION_GUIDE.md`) | nobody knows yet how right the travel times are |
| 6 | Decide if one traffic service may be used. Read its price and its conditions for ambulances first | until then "Live traffic unavailable" |
| 7 | **Permission of GMDA** for its road data | asked for, no answer yet |
| 8 | Ask the hospitals who will say what they can take, and how often | it counts for 6 hours only |
| 9 | **Free space on drive C:** (keep at least 10 GB) | Docker and Windows need room |
| 10 | Tell your friend what changed in the screens and the phone app (`UI_UX_REVIEW.md`, `MOBILE_APP_STATUS.md`, `frontend/handoff/CHANGELOG.md`) before they go on | otherwise two people change the same files |
| 11 | Install the Windows app once from the installer | it was built, not installed |
| 12 | Let a lawyer check the patient data rules in India, and an outside tester the security | before a real patient |
| 13 | Let a person who speaks Hindi read `hindi_review.md`, also the new driver screens in its second part | the texts were written with AI, no person has checked them |
| 14 | Drive once with the phone beside a second person, in Hindi, with the sound on | the voice depends on the phone; it was tested only as text given to the browser |

## Not done, and why

- Public warnings for road users: they stay simulated and only in the demo.
- Traffic colours on our own map: without a permitted live source the way is indigo, "No live traffic". Green, yellow and red are real only on Google's and Mapbox's own maps in Routes, and simulated in Simulation and Practice.
- Real speeds: our own arrival times rest on assumed speeds.
