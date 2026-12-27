# Counts per clip and image size

| clip | imgsz | FPS | tracks | tracks < 0.5 s | direction | car | two_wheeler | auto | bus | truck | van | bicycle | other | total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 13028616_1920_1080_30fps.mp4 | 640 | 37.1 | 199 | 80 | towards camera | 6 | 13 | 16 | 0 | 4 | 0 | 0 | 0 | 39 |
| 13028616_1920_1080_30fps.mp4 | 640 | 37.1 | 199 | 80 | away from camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 13028616_1920_1080_30fps.mp4 | 960 | 35.7 | 276 | 125 | towards camera | 6 | 14 | 12 | 0 | 6 | 0 | 0 | 0 | 38 |
| 13028616_1920_1080_30fps.mp4 | 960 | 35.7 | 276 | 125 | away from camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 13028616_1920_1080_30fps.mp4 | 1280 | 32.1 | 308 | 116 | towards camera | 5 | 13 | 9 | 0 | 10 | 0 | 0 | 0 | 37 |
| 13028616_1920_1080_30fps.mp4 | 1280 | 32.1 | 308 | 116 | away from camera | 0 | 1 | 0 | 0 | 2 | 0 | 0 | 0 | 3 |
| 5009674-hd_1920_1080_25fps.mp4 | 640 | 25.9 | 46 | 15 | towards camera | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 3 |
| 5009674-hd_1920_1080_25fps.mp4 | 640 | 25.9 | 46 | 15 | away from camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5009674-hd_1920_1080_25fps.mp4 | 960 | 32.1 | 70 | 21 | towards camera | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 3 |
| 5009674-hd_1920_1080_25fps.mp4 | 960 | 32.1 | 70 | 21 | away from camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5009674-hd_1920_1080_25fps.mp4 | 1280 | 36.3 | 80 | 21 | towards camera | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| 5009674-hd_1920_1080_25fps.mp4 | 1280 | 36.3 | 80 | 21 | away from camera | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
| 853908-hd_1920_1080_25fps.mp4 | 640 | 29.8 | 58 | 9 | towards camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 853908-hd_1920_1080_25fps.mp4 | 640 | 29.8 | 58 | 9 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | 960 | 35.3 | 75 | 15 | towards camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 853908-hd_1920_1080_25fps.mp4 | 960 | 35.3 | 75 | 15 | away from camera | 10 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| 853908-hd_1920_1080_25fps.mp4 | 1280 | 27.3 | 82 | 21 | towards camera | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 853908-hd_1920_1080_25fps.mp4 | 1280 | 27.3 | 82 | 21 | away from camera | 11 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 41 |

FPS covers detection, group NMS and tracking, not reading or writing video. It varies between runs on a laptop GPU. These counts have NOT been checked against hand counts, so no accuracy is claimed.
