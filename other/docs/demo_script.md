# Demo script (about 3 minutes)

Shows four things: a traffic reroute, "still the fastest route", an accident report read by AI, and an operator
closing a road.

## What is simulated (say this first)

- **SIMULATED:** the ambulance and its movement, the traffic jams (you add them by hand), the accident, and the
  operator's "police confirmed". No real ambulance, traffic feed or police are involved.
- **Real:** the road map (OpenStreetMap), recorded bus speeds where there are any, the routing, and the AI reader,
  which runs on this computer.
- Times are estimates, not validated for ambulances.

## Before

1. Run `.\.venv\Scripts\python.exe start.py`. Wait for the two links. Give the AI reader about a minute to load.
2. Open `http://127.0.0.1:8000/drive/` (narrow window) and `http://127.0.0.1:8000/ops/` (wide window), side by side.
3. Passwords are in `backend\.env`. Sign in: driver window as `driver`, the other as `operator`.

## The 3 minutes

| time | do | say |
|---|---|---|
| 0:00 | Driver: "Start from (SIMULATED position)" → "North of AIIMS". Search "AIIMS Emergency", pick it, press "Start navigation". | "The ambulance position is simulated. The route is worked out on our own road data." |
| 0:20 | Open "Demo controls". Under "SIMULATED traffic", road **Aurobindo Marg Flyover**, press **Heavy**. | "A jam on the last part. No other way is faster, so it says so and keeps the route." |
| 0:40 | Press **Clear all**. Road **Prithviraj Road**, press **Heavy**. Close "Demo controls". | "A jam where there is a better way." |
| 0:55 | Wait (up to 30 seconds). The route changes and is spoken. | "It waits for a second check, so one bad reading cannot move the ambulance. It shows both times, and the driver can keep the old route." |
| 1:20 | Driver: "Report incident" → "I am a passenger". In "Describe it" type `aage accident hua hai, road band hai`. Press **Fill the form from my text**. | "Typed in Hindi mixed with English. A model on this computer fills the form. The driver checks every line." |
| 1:40 | In "Where" choose **Ahead on my route**. Press **Send report**. | "This report says no direction, so it only warns. A report never closes a road." |
| 2:00 | Dashboard: open the new card. | "Who said what, how old, and the driver's own words. Still unverified." |
| 2:15 | Press **Closed**. Choose the road the blue route runs on, then **both directions**. Read the question aloud, type a reason, press the button that starts "Close …". | "The operator chooses exactly what closes. Only an operator or authority can do it, and it is recorded." |
| 2:30 | Watch the driver window. | "Confirmed closed, so the route changes at once and the voice says which road." |
| 2:45 | Driver: menu (☰) → "End trip" → "Yes, end trip". | "The location track of the trip is deleted." |

## If something differs

- **The jam does not reroute:** the ambulance has probably passed the turn. End the trip and start again.
- **The driver is not rerouted after the closure:** the chosen road is not on the route. Reopen it and choose the
  road the blue line runs on.
- **"Send report" stays grey:** a line still says "Choose…". Set it.
- **"Fill the form" stays grey:** the AI reader is still loading. Fill the form by hand instead.
- **To run it again:** end the trip. On the dashboard, reopen the closed road ("Reopen", a reason, "Publish"):
  a closure never expires by itself.

## Extras, if asked (not part of the 3 minutes)

- **Gates:** start from "South of AIIMS" and search "Cygnus Orthocare". The preview warns about gates. On the
  dashboard, in the "Gates" tab, press "Mark locked" on one of them: the driver gets another route.
- **Locked gate, no way round:** start from "South of AIIMS" and search "Lajpat Nagar Colony Hospital". The preview
  shows one gate. On the dashboard find it in the "Gates" tab and press "Mark locked", then on the driver screen cancel
  and choose the hospital again: "No confirmed route: locked gate", and the dashboard shows an alert. "Mark open"
  brings the route back.
- **Wrong way:** while driving on a long two-way road, open "Demo controls" and press "Simulate wrong way". After
  about 12 seconds or more the route turns round.
- **Restart:** stop the server with Ctrl+C and run `start.py` again. Both screens reconnect and the trip carries on.
