# Plan: predict which step will be slow

**Nothing is trained yet.** There are no real transfers, and SIMULATED ones must not be used for training: their times
come from our own simulator, so a model would only learn the simulator.

## What is saved now

When a case closes, one row goes to the table `wf_step_times`: priority, needs, ambulance type, hospitals, hour, weekday,
month, how many hospitals and ambulances were used, the arrival estimate at departure, and the minutes of each step.
No patient code, no typed text, no user name. Each row says whether it is SIMULATED.
`ML/scripts/export_step_times.py` writes them to a CSV file.

Two cautions: cancelled cases are not saved, and a step's time is when somebody tapped the button, which can be late.
The transfer ends at the first of the two handover taps. The wait for the other tap (`hospital_confirms` or `driver_finishes`) is
paperwork: never train on it as transfer time.

## Later, in this order

1. **Collect.** Real cases, with permission from the hospitals. Under about 200 finished cases, use averages only.
2. **Simple first.** The middle value (median) per step, by hospital and hour. This is what a model has to beat.
3. **Model.** Gradient-boosted trees, one per step, giving a range (10%, 50%, 90%), not one number.
4. **Check fairly.** Train on earlier months, test on later ones. Report the middle error and how often the real time
   falls inside the range. Use it only if it clearly beats the medians.
5. **Arrival time.** With `eta_at_departure_min` against the real travel minutes, correct the arrival estimate, which now
   comes from bus speeds and is not validated for ambulances.
6. **Use.** Only as a warning, such as "handover here is often slow at this hour". It never chooses a hospital.
