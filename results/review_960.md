# Part B review at imgsz 960 (not checked against hand counts)

| clip | stage | tracks | short_tracks | merged | rejoined | direction | car | two_wheeler | auto | bus | truck | van | bicycle | other | total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 13028616_1920_1080_30fps.mp4 | 0 before | 276 | 125 | 0 | 0 | towards camera | 6 | 14 | 12 | 0 | 6 | 0 | 0 | 0 | 38 |
| 13028616_1920_1080_30fps.mp4 | 1 + merge | 272 | 122 | 4 | 0 | towards camera | 6 | 14 | 12 | 0 | 6 | 0 | 0 | 0 | 38 |
| 13028616_1920_1080_30fps.mp4 | 2 + rejoin | 265 | 115 | 4 | 7 | towards camera | 6 | 14 | 12 | 0 | 6 | 0 | 0 | 0 | 38 |
| 13028616_1920_1080_30fps.mp4 | 3 + new counting (after) | 265 | 115 | 4 | 7 | towards camera | 6 | 12 | 12 | 0 | 6 | 0 | 0 | 0 | 36 |
| 13028616_1920_1080_30fps.mp4 | x buffer 60 + all fixes (not used) | 253 | 99 | 4 | 5 | towards camera | 6 | 13 | 12 | 0 | 6 | 0 | 0 | 0 | 37 |
| 13028616_1920_1080_30fps.mp4 | x buffer 60 + all fixes (not used) | 253 | 99 | 4 | 5 | away from camera | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| 13028616_1920_1080_30fps.mp4 | x buffer 90 + all fixes (not used) | 242 | 91 | 4 | 5 | towards camera | 6 | 13 | 12 | 0 | 6 | 0 | 0 | 0 | 37 |
| 13028616_1920_1080_30fps.mp4 | x buffer 90 + all fixes (not used) | 242 | 91 | 4 | 5 | away from camera | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| 5009674-hd_1920_1080_25fps.mp4 | 0 before | 70 | 21 | 0 | 0 | towards camera | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 3 |
| 5009674-hd_1920_1080_25fps.mp4 | 0 before, new line | 70 | 21 | 0 | 0 | right to left | 4 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 6 |
| 5009674-hd_1920_1080_25fps.mp4 | 1 + merge | 69 | 20 | 1 | 0 | right to left | 4 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 6 |
| 5009674-hd_1920_1080_25fps.mp4 | 2 + rejoin | 68 | 18 | 1 | 1 | right to left | 4 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 6 |
| 5009674-hd_1920_1080_25fps.mp4 | 3 + new counting (after) | 68 | 18 | 1 | 1 | right to left | 4 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 6 |
| 5009674-hd_1920_1080_25fps.mp4 | x buffer 60 + all fixes (not used) | 66 | 17 | 1 | 1 | right to left | 5 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 7 |
| 5009674-hd_1920_1080_25fps.mp4 | x buffer 90 + all fixes (not used) | 65 | 17 | 1 | 1 | right to left | 5 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 7 |
| 853908-hd_1920_1080_25fps.mp4 | 0 before | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | 1 + merge | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | 2 + rejoin | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | 3 + new counting (after) | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | x buffer 60 + all fixes (not used) | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | x buffer 90 + all fixes (not used) | 75 | 15 | 0 | 0 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |

## Crossings lost and gained against the old rules, on the same line

| clip | lost | gained | lost_groups |
|---|---|---|---|
| 13028616_1920_1080_30fps.mp4 | 2 | 0 | two_wheeler, two_wheeler |
| 5009674-hd_1920_1080_25fps.mp4 | 0 | 0 |  |
| 853908-hd_1920_1080_25fps.mp4 | 0 | 0 |  |

## Merged tracks

| clip | kept | removed | group | removed_group |
|---|---|---|---|---|
| 13028616_1920_1080_30fps.mp4 | 531 | 656 | auto | truck |
| 13028616_1920_1080_30fps.mp4 | 540 | 635 | car | truck |
| 13028616_1920_1080_30fps.mp4 | 678 | 722 | auto | truck |
| 13028616_1920_1080_30fps.mp4 | 688 | 826 | auto | truck |
| 5009674-hd_1920_1080_25fps.mp4 | 26 | 50 | van | car |

## Rejoins: 8 in total, examples

- results/rejoins/1_13028616_1920_1080_30fps_52-76.jpg
- results/rejoins/2_13028616_1920_1080_30fps_1018-1023.jpg
- results/rejoins/3_13028616_1920_1080_30fps_268-349.jpg
- results/rejoins/4_13028616_1920_1080_30fps_621-655.jpg
- results/rejoins/5_5009674-hd_1920_1080_25fps_68-77.jpg
