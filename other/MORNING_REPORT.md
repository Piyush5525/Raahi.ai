# Morning report (overnight round, 2026-12-24)

**Later on 24 Dec (final fixes):** questions 1 to 3 and 6 below are answered and done. The window is 30 minutes and
needs no recorder change. A report with no direction now only warns, and the operator chooses road and direction.
500 new trips: backend/results/reroute/final500.md. **The bus recorder is stopped** (PC reboot, 19:29 IST); start it with
`.\.venv\Scripts\python.exe backend\src\bus_recorder.py start`.

## In 5 lines

1. All six parts are done, and all tests pass on the last full run.
2. The new rerouting rule makes fewer trips worse than the old rule, but does not save more time on average.
3. We do not yet know how long real slowdowns last. We need about 9 more days of bus recording.
4. I made one serious mistake at night (bus speeds on wrong roads). The tests caught it and it is fixed.
5. Nothing was merged, pushed or deployed. The work is on the `master-build` branch.

## Tests

| what | result |
|---|---|
| Unit tests | 429 passed |
| Browser tests, 3 rounds after the fix | 90 of 90 passed in each round |
| Demo script, followed from a fresh start after the fix | worked to the end |

**What failed first.** The first 3-round browser run had 3 failures in every round.

- Two were my fault. To show one spelling of each road name, I renamed roads too early. Recorded bus speeds are filed by
  road link, and links are cut by name, so speeds could land on the wrong road. Fixed; a new test guards it
  (DECISIONS 79). The 500-trip results below were made before this mistake.
- The third (Hindi night-mode reroute) passes now, in all 3 rounds. I have not proven why it failed.

One screenshot test also failed once earlier in the night and passed when run again.

No existing test or expected result was changed. New tests were added.

## 500 new trips (SIMULATED, run once)

Compared with never changing route for traffic (mean arrival 1445 s):

| rule | mean seconds saved | trips 30 s+ faster | trips 30 s+ worse | worst loss (s) |
|---|---|---|---|---|
| old rule | 22.1 | 81 | 45 | 406 |
| new rule | 20.8 | 62 | 24 | 406 |
| perfect router (knows the future) | 73.7 | 220 | 0 | 0 |

- The new rule beats never changing route (95% range of the mean saving: 12.7 to 29.2 s), by the test written before the run.
- It is **not** better than the old rule on average. It trades some helped trips for about half as many harmed ones.
- The worst loss did not improve.
- These are simulations. They say nothing proven about real ambulance times.

## How long slowdowns last

**Not enough data.** From 15 hours of recording on 1 day: where at least 5 buses were seen, 11 slowdowns finished (90
were cut off), with a middle length of about 10 minutes (half between 7.5 and 27.5). We want 100 finished slowdowns over
at least 3 days: **about 9 more days**. The rule's "a slowdown lasts 5 minutes on average" is a value tuned on
simulation, not measured.

## Screenshots to look at

1. [New route on a small phone](../frontend/results/review/round2/driver_5_new_route_360_day.jpg)
2. [The same in Hindi](../frontend/results/review/round2/driver_5_new_route_360_hi.jpg)
3. [The same at night](../frontend/results/review/round2/driver_5_new_route_360_night.jpg)
4. [Traffic reroute with both times](../frontend/results/e2e/44_traffic_reroute.png) (SIMULATED)
5. [Operator choosing the road at a junction](../frontend/results/e2e/50_ops_choose_road.png)

## Problems left

- The bus speeds cover very little road: with a 15-minute window, 2.8% of main road length. Most routes will say
  "limited traffic data".
- In the report form, the text can name one road while "Ahead on my route" puts the report on another. The demo text
  names no road.
- A report with no direction blocks every road near the spot. The confirmation now lists them all, but the card and the
  red button name only one (screenshot 5).
- The direction wording there is long and hard to read.
- Some heavy test runs ran out of memory earlier in the night while other programs were open.

## What I need from you

1. **15 or 30 minute window?** 30 minutes covers more road (7.4% against 2.8%) with the same error. It needs a change to
   the recorder's rule and a recorder restart, so I left 15.
2. **Old or new rerouting rule?** New: fewer harmed trips. Old: more helped trips. I left the new one in.
3. **A report with no direction:** should it block all nearby roads (now) or only the named one?
4. **Check the new Hindi words:** "मिनट" and "ट्रैफ़िक की जानकारी कम है".
5. **Keep recording** for about 9 more days.
6. Optional: delete the unused TomTom key from `.env`.

## Note on the bus recorder

It was stopped and started again at 02:28 from a PowerShell terminal in the IDE. I did not do that. It was still writing
data at 11:31.
