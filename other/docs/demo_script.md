# Demo script (about 3 minutes)

Shows four things: a jam and a better way, an accident report in the driver's own words, an operator who closes a road, and the driver sent another way at once.

## Say this first

- **SIMULATED:** the ambulance and its movement, the traffic, the accident and the operator's "confirmed". No real ambulance, traffic feed or police take part.
- **Real:** the roads and hospitals of Gurugram (OpenStreetMap and the hospital list), the routing, and the rules.
- Times are estimates, not tested with ambulances.

## Before

1. `powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services`, then `.\.venv\Scripts\python.exe start.py --demo`. The AI reader needs about a minute to load.
2. Open <http://127.0.0.1:8000/> in two private windows: a narrow one as `driver`, a wide one as `operator`. The passwords are in `backend\.env`.

## The 3 minutes

| time | do | say |
|---|---|---|
| 0:00 | Driver: **Practice**. Choose the start and a hospital. The ways appear with minutes and distance. | "The ways are worked out on the real roads. The colours show the traffic; here it is made up." |
| 0:20 | **Start practice drive**. | "The ambulance follows the road. The next turn is on the screen and spoken, in English or Hindi." |
| 0:35 | Add **Heavy traffic** to a road ahead. | "Red means that it hardly moves." |
| 0:50 | Wait for the offer, then take it or keep the present way. | "It waits for a second check, so one bad reading moves nobody. Both times are shown. The driver decides." |
| 1:20 | Driver: **Report incident**, **Use my position**, then "describe it in your own words": `aage accident hua hai, road band hai`. **Fill the form from my words**, check the lines, **Send the report**. | "A model on this computer fills in the form. A person checks and sends it. A report alone never closes a road." |
| 1:50 | Operator: **Road reports**, open the new report. | "Who said what, how old it is, and why it stands first." |
| 2:10 | **Decide status**, **Closed**, choose road, direction and reason, **Check and publish**, **Publish**. | "Only an operator or the authority can do this, and it is written down." |
| 2:25 | Watch the driver. | "The closure is confirmed, so the way changes at once and the voice says why." |
| 2:45 | Driver: end the drive. | "The track of a practice drive is deleted." |

## If something differs

- **No better way is offered:** the ambulance has passed the turn, or there is none. The page then says that this is still the best way.
- **The driver is not sent another way after the closure:** the chosen road or direction is not on the way ahead.
- **The reader is not ready:** fill in the form by hand.

## Extras

- **Gates:** operator, **Gates**, search a road, mark a gate locked. New ways go around it. If a gate is the only way in, the driver is told so and no way is made up.
- **Everything on one screen:** the page **Simulation** starts, pauses and resets a drive, and adds traffic, accidents and closures.
- **Restart:** stop the server and start it again. The pages connect again and the drive goes on.
