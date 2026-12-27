"""Remove duplicate boxes within a vehicle group.

The model's own NMS only compares boxes of the same fine class, so one lorry
can come out as both "Truck" and "LCV". This compares all classes of a group.
"""
import torch
from torchvision.ops import batched_nms

from vehicle_groups import GROUPS, group_of

GROUP_NMS_IOU = 0.5


def keep_indices(boxes, scores, class_names, iou_thres=GROUP_NMS_IOU):
    """Indices to keep, most confident first. boxes is an (n, 4) x1, y1, x2, y2 tensor."""
    if len(class_names) == 0:
        return torch.empty(0, dtype=torch.long)
    group_ids = torch.tensor([GROUPS.index(group_of(n)) for n in class_names], device=boxes.device)
    return batched_nms(boxes.float(), scores.float(), group_ids, iou_thres)


def dedupe_result(result, iou_thres=GROUP_NMS_IOU):
    """Ultralytics result -> the same result without same-group duplicates."""
    b = result.boxes
    names = [result.names[int(c)] for c in b.cls.tolist()]
    return result[keep_indices(b.xyxy, b.conf, names, iou_thres)]
