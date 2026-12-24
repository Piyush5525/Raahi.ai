# Recent BUS speed windows

15 hours of recorded data. Main roads: 2025 links, 502 km (both directions). A link needs 5 buses in the window. Error: how far the window's speed is from what the buses of the next 5 minutes did (middle value). Errors are compared only where all three windows have a speed.

| window | main road length with a speed | all roads | error | comparisons |
|---|---|---|---|---|
| 15 min | 2.8% | 0.7% | 14% | 2952 |
| 20 min | 4.4% | 1.2% | 14% | 2952 |
| 30 min | 7.4% | 1.9% | 14% | 2952 |

Named main roads with a speed on at least one stretch, at an average moment (of 217): 15 min 14, 20 min 19, 30 min 27.

Longest good window: 30 minutes (predicts no more than 1 point worse than 15).
The app uses 30 minutes. The recorder keeps 20; the app keeps the rest itself (src/live_bus.py).
Links left out elsewhere for traffic signals: 788. They are kept here.
