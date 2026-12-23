# Demo script (under 3 minutes)

The ambulance position is SIMULATED. ETAs are estimates, not validated for ambulances.

**Before:** run `.\.venv\Scripts\python.exe start.py`. Open `http://127.0.0.1:8000/drive/` (narrow window) and
`http://127.0.0.1:8000/ops/` (wide window), side by side. Passwords are in `.env`.

| time | do | say |
|---|---|---|
| 0:00 | Driver: sign in as `driver`. Start from "North of AIIMS", search "AIIMS Emergency" and pick it. | "A route on our own road data: no outside map tiles." |
| 0:25 | Press "Start navigation". | "Next turn, the one after it, time left and arrival. The position is simulated." |
| 0:45 | Driver: "Report incident" → "I am a passenger" → "Ahead on my route" → "No, road closed" → "Send report". | "An app report only warns. The route does not change." |
| 1:10 | Dashboard: sign in as `operator`, open the card. | "Source, age, direction, why it has this priority. Still unverified." |
| 1:30 | "Closed", check the section, direction and length, type a reason, press "Close Aurobindo Marg, southbound". | "Only an operator can do this, and it is recorded." |
| 1:45 | Watch the driver window. | "Old route faded, closure marked, new route; the voice says which road closed and roughly how much longer." |
| 2:15 | Dashboard: "Reopen", type a reason, "Publish". | "A closure never expires by itself. Only reopening lifts it." |
| 2:35 | Driver: menu (☰) → "End trip" → "Yes, end trip". | "The location track of the trip is deleted." |

The ambulance keeps driving after the report is sent (the report is 500 m ahead). If you are slow and it has already
passed the place, send a new report. If there is no legal way round, the app says so; that is correct behaviour.

## Extras, if asked (not part of the 3 minutes)

- **Gates:** start from "South of AIIMS" and search "Cygnus Orthocare". The preview warns about gates. On the
  dashboard, in the "Gates" tab, press "Mark locked" on one of them: the driver gets another route.
- **Locked gate, no way round:** start from "South of AIIMS" and search "Lajpat Nagar Colony Hospital". The preview
  shows one gate. On the dashboard find it in the "Gates" tab and press "Mark locked", then on the driver screen cancel and
  choose the hospital again: "No confirmed route: locked gate", and the dashboard shows an alert. "Mark open" brings
  the route back.
- **Wrong way:** while driving on a long two-way road, open "Demo controls" and press "Simulate wrong way". After about 12 seconds or more the
  route turns round.
- **Restart:** stop the server with Ctrl+C and run `start.py` again. Both screens reconnect and the trip carries on.
