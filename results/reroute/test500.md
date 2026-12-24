# 500 new SIMULATED trips (not evidence about real ambulance times)

New-rule settings: min_saving_s = 60, persist_s = 300, far_weight = 1, age_weight = 0, weak_weight = 0.5, near_factor = 1

Never changing route for traffic: mean arrival 1445 s.

| compared with never changing | mean seconds saved | trips 30 s+ faster | trips 30 s+ worse | worst loss (s) |
|---|---|---|---|---|
| old rule | 22.1 | 81 | 45 | 406 |
| new rule | 20.8 | 62 | 24 | 406 |
| perfect router | 73.7 | 220 | 0 | 0 |

New rule, 95% interval of the mean saving: 12.7 to 29.2 s.
Route changed on 179 trips (old) and 110 (new).
**Clearly better than never changing: yes.**
