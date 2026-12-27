# Hand counts vs model (imgsz 960)

## 13028616_1920_1080_30fps.mp4

**Note:** Provisional. These hand counts are a SECOND count, made after seeing the model's numbers (first count: car 16, two_wheeler 24, auto 22, truck 2).

| group and direction | manual | before fixes | after fixes | live S | live X |
|---|---|---|---|---|---|
| car towards camera | 8 | 6 | 6 | 7 | 7 |
| two_wheeler towards camera | 16 | 14 | 12 | 13 | 18 |
| auto towards camera | 17 | 12 | 12 | 13 | 16 |
| truck towards camera | 7 | 6 | 6 | 5 | 6 |
| two_wheeler away from camera | 0 | 0 | 0 | 0 | 1 |
| truck away from camera | 0 | 0 | 0 | 0 | 1 |
| TOTAL | 48 | 38 | 36 | 38 | 49 |
| sum of per-group errors | - | 10 | 12 | 10 | 7 |

## 5009674-hd_1920_1080_25fps.mp4

SKIPPED: not counted by hand.

## 853908-hd_1920_1080_25fps.mp4

| group and direction | manual | before fixes | after fixes | live S | live X |
|---|---|---|---|---|---|
| car away from camera | 13 | 10 | 10 | 10 | 9 |
| two_wheeler away from camera | 30 | 30 | 30 | 30 | 30 |
| truck away from camera | 0 | 0 | 0 | 0 | 1 |
| TOTAL | 43 | 40 | 40 | 40 | 40 |
| sum of per-group errors | - | 3 | 3 | 3 | 5 |

A matching total can hide errors that cancel out. Even the per-group error sum cannot see a miss and a false count of the same group.
