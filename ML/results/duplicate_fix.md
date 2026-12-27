# Duplicate-box fix (100 test images, conf 0.25)

| imgsz | variant | boxes | duplicates | any_overlaps | P all | R all | P two_wheeler | R two_wheeler | P auto | R auto |
|---|---|---|---|---|---|---|---|---|---|---|
| 640 | current | 1132 | 69 | 81 | 0.815 | 0.768 | 0.873 | 0.758 | 0.927 | 0.808 |
| 640 | agnostic 0.5 | 1059 | 8 | 8 | 0.869 | 0.765 | 0.876 | 0.758 | 0.932 | 0.808 |
| 640 | agnostic 0.7 | 1171 | 118 | 122 | 0.789 | 0.769 | 0.853 | 0.763 | 0.896 | 0.808 |
| 640 | group NMS 0.5 | 1063 | 0 | 12 | 0.867 | 0.767 | 0.873 | 0.758 | 0.927 | 0.808 |
| 960 | current | 1338 | 80 | 100 | 0.755 | 0.840 | 0.842 | 0.855 | 0.868 | 0.877 |
| 960 | agnostic 0.5 | 1253 | 13 | 14 | 0.801 | 0.835 | 0.842 | 0.855 | 0.868 | 0.872 |
| 960 | agnostic 0.7 | 1450 | 209 | 218 | 0.695 | 0.839 | 0.804 | 0.858 | 0.787 | 0.872 |
| 960 | group NMS 0.5 | 1258 | 0 | 20 | 0.803 | 0.840 | 0.843 | 0.855 | 0.886 | 0.877 |
| 1280 | current | 1382 | 88 | 111 | 0.698 | 0.802 | 0.791 | 0.826 | 0.826 | 0.842 |
| 1280 | agnostic 0.5 | 1289 | 11 | 14 | 0.740 | 0.794 | 0.792 | 0.824 | 0.829 | 0.837 |
| 1280 | agnostic 0.7 | 1608 | 330 | 339 | 0.600 | 0.802 | 0.766 | 0.829 | 0.631 | 0.842 |
| 1280 | group NMS 0.5 | 1294 | 0 | 23 | 0.743 | 0.800 | 0.793 | 0.826 | 0.830 | 0.842 |

duplicates = boxes overlapping (IoU > 0.5) a more confident box of the same group. Group NMS at 0.5 makes this 0 by definition, so judge it on precision and recall. any_overlaps also counts overlaps between different groups, some of which are real neighbours.

Choice: **group NMS 0.5**
