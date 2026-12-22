import pytest

from vehicle_groups import COCO_TO_GROUP, GROUPS, group_of

# Exactly as spelled by the model (model.names) and by the validation JSON.
MODEL_NAMES = ["Hatchback", "Sedan", "SUV", "MUV", "Bus", "Truck", "Three-wheeler", "Two-wheeler",
               "LCV", "Mini-bus", "tempo-traveller", "bicycle", "Van", "Others"]
JSON_NAMES = ["Hatchback", "Sedan", "SUV", "MUV", "Bus", "Truck", "Three-wheeler", "Two-wheeler",
              "LCV", "Mini-bus", "Tempo-traveller", "Bicycle", "Van", "Others"]
EXPECTED = ["car", "car", "car", "car", "bus", "truck", "auto", "two_wheeler",
            "truck", "bus", "van", "bicycle", "van", "other"]


@pytest.mark.parametrize("names", [MODEL_NAMES, JSON_NAMES])
def test_every_class_gets_the_right_group(names):
    assert [group_of(n) for n in names] == EXPECTED


def test_readme_spelling_of_other():
    assert group_of("Other") == "other"


def test_all_groups_are_used():
    assert set(EXPECTED) == set(GROUPS)


def test_unknown_class_raises():
    with pytest.raises(ValueError):
        group_of("tractor")


def test_coco_comparison_has_no_auto():
    assert sorted(COCO_TO_GROUP.values()) == ["bus", "car", "truck", "two_wheeler"]
