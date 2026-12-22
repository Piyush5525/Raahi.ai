"""Map fine-grained UVH-26 (and COCO) class names to the groups used by Raahi.ai.

Matching is always by NAME. The model and the labels spell some names
differently ("tempo-traveller" / "Tempo-traveller", "Others" / "Other").
"""

GROUPS = ["car", "two_wheeler", "auto", "bus", "truck", "van", "bicycle", "other"]

_GROUP_CLASSES = {
    "car": ["Hatchback", "Sedan", "SUV", "MUV"],
    "two_wheeler": ["Two-wheeler"],
    "auto": ["Three-wheeler"],
    "bus": ["Bus", "Mini-bus"],
    "truck": ["Truck", "LCV"],
    "van": ["Van", "Tempo-traveller"],
    "bicycle": ["Bicycle"],
    "other": ["Other"],
}

_ALIASES = {"others": "other"}

# Only these COCO classes can be compared fairly. COCO has no auto-rickshaw.
COCO_TO_GROUP = {"car": "car", "motorcycle": "two_wheeler", "bus": "bus", "truck": "truck"}


def normalize(name):
    key = name.strip().lower()
    return _ALIASES.get(key, key)


_LOOKUP = {normalize(c): g for g, classes in _GROUP_CLASSES.items() for c in classes}


def group_of(class_name):
    """Group for a UVH-26 class name. Unknown names raise, so typos cannot hide."""
    try:
        return _LOOKUP[normalize(class_name)]
    except KeyError:
        raise ValueError(f"Unknown vehicle class: {class_name!r}") from None
