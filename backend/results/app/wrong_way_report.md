# Wrong-way check under SIMULATED GPS noise

Settings (config/route.yaml, ASSUMPTION): {'min_fixes': 12, 'max_fixes': 30, 'moved_m': 35, 'angle_deg': 135}. One position a second.

## False calls per hour (vehicle not going the wrong way; 10 simulated hours each)

| speed | noise 5 m | noise 8 m | noise 10 m | noise 15 m |
|---|---|---|---|---|
| standing | 0.0 | 0.0 | 0.0 | 0.2 |
| forward 2 m/s | 0.0 | 0.0 | 0.0 | 0.0 |
| forward 8 m/s | 0.0 | 0.0 | 0.0 | 0.0 |

## Going the wrong way: noticed within 60 positions, and after how many (median of 200 runs)

| speed | noise 5 m | noise 10 m |
|---|---|---|
| 1 m/s | not noticed | not noticed |
| 2 m/s | 12% after 44 | 69% after 38 |
| 3 m/s | 100% after 24 | 100% after 24 |
| 4 m/s | 100% after 18 | 100% after 18 |
| 8 m/s | 100% after 12 | 100% after 12 |
