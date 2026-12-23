# System 3 pilot: validation results only

Output means **possible collision, for an operator**. It never confirms an accident.
The geo-aware test split has not been used. Thresholds were chosen on these same validation clips
(best window F1), and early stopping used them too, so the numbers are optimistic.

- Validation: 105 clips, 391 normal windows, 788 incident windows (67% of labelled), 156 ignored.
- Training: 297 clips, 1368 normal and 2185 incident windows.
- False alarms are measured on **0.077 hours** of footage before accidents.
- Models show the mean over 3 seeds (lowest-highest).

## Windows

| model | precision | recall | PR-AUC |
|---|---|---|---|
| Baseline 1: always normal | - | 0.00 | 0.67 |
| Baseline 2: sudden motion change | 0.67 | 0.99 | 0.70 |
| Model A: GRU, whole frame | 0.69 (0.68-0.71) | 0.96 (0.94-0.98) | 0.77 (0.77-0.77) |
| Model B: GRU, whole + tiles | 0.70 (0.67-0.72) | 0.97 (0.95-1.00) | 0.78 (0.77-0.80) |
| One frame, whole (no GRU) | 0.68 (0.67-0.68) | 0.99 (0.99-1.00) | 0.79 (0.78-0.79) |
| One frame, whole + tiles (no GRU) | 0.72 (0.69-0.74) | 0.94 (0.91-0.98) | 0.81 (0.79-0.82) |

## Accidents and false alarms (one alarm per event)

| model | detected | median delay s | false alarms per hour | false alarm events | already alarming before |
|---|---|---|---|---|---|
| Baseline 1: always normal | 0 of 105 | - | 0 | 0 | 0 |
| Baseline 2: sudden motion change | 105 of 105 | 0.3 | 790 | 61 | 60 |
| Model A: GRU, whole frame | 103 (102-104) of 105 | 0.3 (0.3-0.3) | 704 (673-751) | 54 (52-58) | 51 (46-57) |
| Model B: GRU, whole + tiles | 104 (103-105) of 105 | 0.3 (0.3-0.3) | 725 (635-777) | 56 (49-60) | 53 (47-59) |
| One frame, whole (no GRU) | 105 (104-105) of 105 | 0.3 (0.3-0.3) | 773 (764-777) | 60 (59-60) | 59 (58-60) |
| One frame, whole + tiles (no GRU) | 102 (100-105) of 105 | 0.3 (0.3-0.4) | 678 (635-738) | 52 (49-57) | 46 (41-55) |

**The best-F1 threshold is not usable.** 60 validation clips have footage before the accident, and at this threshold the models are already alarming in most of them.

## Within one clip: are accident windows scored above earlier ones?

Same camera, so camera or scene clues cannot help. 0.50 = no skill, 1.00 = perfect.

| model | mean over 60 clips |
|---|---|
| Baseline 1: always normal | 0.50 |
| Baseline 2: sudden motion change | 0.42 |
| Model A: GRU, whole frame | 0.64 (0.60-0.67) |
| Model B: GRU, whole + tiles | 0.68 (0.66-0.70) |
| One frame, whole (no GRU) | 0.59 (0.53-0.63) |
| One frame, whole + tiles (no GRU) | 0.66 (0.63-0.68) |

## Stricter operating point: at most 60 false alarms per hour

Added after seeing the best-F1 result; also chosen on validation.

| model | precision | recall | detected | median delay s | false alarms per hour |
|---|---|---|---|---|---|
| Baseline 1: always normal | - | 0.00 | 0 of 105 | - | 0 |
| Baseline 2: sudden motion change | 0.81 | 0.06 | 12 of 105 | 0.6 | 52 |
| Model A: GRU, whole frame | 0.85 (0.81-0.87) | 0.13 (0.12-0.14) | 23 (21-26) of 105 | 1.1 (0.8-1.2) | 52 (52-52) |
| Model B: GRU, whole + tiles | 0.86 (0.80-0.91) | 0.13 (0.05-0.18) | 20 (7-28) of 105 | 0.9 (0.6-1.0) | 52 (52-52) |
| One frame, whole (no GRU) | 0.90 (0.88-0.93) | 0.13 (0.12-0.15) | 26 (19-30) of 105 | 0.8 (0.4-1.1) | 43 (26-52) |
| One frame, whole + tiles (no GRU) | 0.90 (0.88-0.92) | 0.13 (0.10-0.15) | 27 (22-31) of 105 | 0.8 (0.7-1.1) | 47 (39-52) |

## Share of accidents detected at an equal false-alarm limit

| model | at most 60 per hour | at most 12 per hour |
|---|---|---|
| Baseline 1: always normal | 0.00 | 0.00 |
| Baseline 2: sudden motion change | 0.11 | 0.03 |
| Model A: GRU, whole frame | 0.22 (0.20-0.25) | 0.06 (0.05-0.07) |
| Model B: GRU, whole + tiles | 0.19 (0.07-0.27) | 0.03 (0.02-0.06) |
| One frame, whole (no GRU) | 0.24 (0.18-0.29) | 0.08 (0.07-0.09) |
| One frame, whole + tiles (no GRU) | 0.25 (0.21-0.30) | 0.11 (0.05-0.20) |

## Share of accidents detected by group, at the stricter point (mean over seeds)

| group | value | clips | motion | A | B | A1 | B1 |
|---|---|---|---|---|---|---|---|
| type | head-on | 10 | 0.20 | 0.30 | 0.20 | 0.33 | 0.40 |
| type | rear-end | 12 | 0.08 | 0.19 | 0.17 | 0.22 | 0.22 |
| type | sideswipe | 15 | 0.07 | 0.18 | 0.11 | 0.20 | 0.27 |
| type | single | 19 | 0.16 | 0.14 | 0.16 | 0.21 | 0.21 |
| type | t-bone | 49 | 0.10 | 0.24 | 0.23 | 0.26 | 0.24 |
| day_time | day | 82 | 0.06 | 0.27 | 0.24 | 0.29 | 0.31 |
| day_time | night | 23 | 0.30 | 0.03 | 0.03 | 0.09 | 0.06 |
| quality | Excellent | 13 | 0.00 | 0.15 | 0.18 | 0.15 | 0.26 |
| quality | Fine | 26 | 0.12 | 0.26 | 0.23 | 0.26 | 0.26 |
| quality | Good | 32 | 0.06 | 0.22 | 0.18 | 0.24 | 0.27 |
| quality | Poor | 19 | 0.16 | 0.14 | 0.14 | 0.14 | 0.18 |
| quality | Very_Poor | 15 | 0.27 | 0.29 | 0.22 | 0.44 | 0.31 |

## My clips (no accident labelled): share of windows in alarm

Best-F1 threshold / stricter threshold.

| clip | seconds | motion | A | B | A1 | B1 |
|---|---|---|---|---|---|---|
| 13028616_1920_1080_30fps | 31 | 100% / 0% | 100% / 24% | 100% / 36% | 100% / 18% | 100% / 75% |
| 5009674-hd_1920_1080_25fps | 21 | 100% / 10% | 96% / 7% | 100% / 23% | 100% / 15% | 100% / 50% |
| 853908-hd_1920_1080_25fps | 14 | 100% / 0% | 100% / 29% | 97% / 0% | 100% / 6% | 95% / 15% |

## Learning curve: validation PR-AUC by number of training clips

| clips | A | B |
|---|---|---|
| 100 | 0.765 (0.756-0.778) | 0.762 (0.752-0.767) |
| 200 | 0.764 (0.760-0.770) | 0.776 (0.769-0.785) |
| 300 | 0.768 (0.766-0.770) | 0.784 (0.774-0.798) |

## Cost

- Features: 27357 frames in 11.1 min, peak GPU memory reserved 1084 MiB.
- Training all 24 runs: 1.5 min, peak 1168 MiB.
