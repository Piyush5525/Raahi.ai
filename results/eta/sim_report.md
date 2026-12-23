# System 4 matching and speed: SIMULATED trips on a FICTIONAL network

Fixes every 25-45 s, GPS noise 10 m, 15% missing, seed 1. Not real data.

| scenario | trips | steps matched | matched path that is right | true path recovered | segments on the wrong level | link speed error, median | link speed error, 9 in 10 below | link traversals |
|---|---|---|---|---|---|---|---|---|
| random routes | 300 | 76.7% | 99.1% | 67.0% | 0 | 8.5% | 25.9% | 983 |
| parallel roads | 100 | 82.1% | 99.1% | 65.9% | 0 | 9.7% | 28.3% | 141 |
| flyover | 100 | 1.7% | 100.0% | 0.5% | 0 | none | none | 0 |
| road below | 100 | 1.9% | 100.0% | 0.7% | 0 | none | none | 0 |
| U-turn | 100 | 51.0% | 100.0% | 39.5% | 0 | 10.0% | 28.9% | 40 |
| random routes, 20 m noise | 300 | 69.4% | 96.3% | 58.4% | 2 | 9.7% | 28.9% | 815 |
| random routes, 40 % missing | 300 | 66.5% | 97.2% | 49.9% | 0 | 11.4% | 30.6% | 647 |
