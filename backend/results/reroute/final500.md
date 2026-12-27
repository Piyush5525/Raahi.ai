# 500 new SIMULATED trips (not evidence about real ambulance times)

New-rule settings: min_saving_s = 60, persist_s = 300, far_weight = 1, age_weight = 0, weak_weight = 0.5, near_factor = 1

Never changing route for traffic: mean arrival 1462 s.

| compared with never changing | mean seconds saved | trips 30 s+ faster | trips 30 s+ worse | worst loss (s) |
|---|---|---|---|---|
| old rule | 19.2 | 70 | 53 | 485 |
| new rule | 21.5 | 54 | 22 | 355 |
| perfect router | 77.5 | 220 | 0 | 0 |

New rule, 95% interval of the mean saving: 12.8 to 30.8 s.
Route changed on 173 trips (old) and 91 (new).
**Clearly better than never changing: yes.**
