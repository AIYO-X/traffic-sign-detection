"""单元测试：categories 类别体系一致性。"""
from __future__ import annotations

from app.detection.categories import (
    CATEGORIES,
    CLASS_NAMES,
    GROUP_BY_NAME,
    LABEL_BY_NAME,
    WARNING_CLASSES,
)

TRAFFIC_LIGHT_TAIL = [
    "traffic_light_red",
    "traffic_light_green",
    "traffic_light_yellow",
    "traffic_light_off",
]


def test_class_count_is_28():
    assert len(CLASS_NAMES) == 28
    assert len(CATEGORIES) == 28


def test_ids_are_unique_and_ordered():
    ids = [category.id for category in CATEGORIES]
    assert ids == list(range(28))


def test_class_names_align_with_categories():
    assert CLASS_NAMES == [category.name for category in CATEGORIES]


def test_warning_classes_are_blank_and_error_only():
    assert WARNING_CLASSES == frozenset({"blank_sign", "error_sign"})


def test_label_and_group_mappings_are_complete():
    assert set(LABEL_BY_NAME) == set(CLASS_NAMES)
    assert set(GROUP_BY_NAME) == set(CLASS_NAMES)
    assert all(group in {"sign", "road"} for group in GROUP_BY_NAME.values())
    assert all(label for label in LABEL_BY_NAME.values())


def test_group_partition_matches_id_boundary():
    for category in CATEGORIES:
        if category.id <= 19:
            assert category.group == "sign"
        else:
            assert category.group == "road"


def test_traffic_light_states_are_appended_at_tail():
    assert CLASS_NAMES[24:] == TRAFFIC_LIGHT_TAIL
    assert [LABEL_BY_NAME[name] for name in TRAFFIC_LIGHT_TAIL] == [
        "红灯", "绿灯", "黄灯", "熄灭红绿灯",
    ]


def test_spot_check_chinese_labels():
    expected = {
        "speed_limit_20": "限速20标志",
        "warning_curve": "弯道/危险警告标志",
        "prohibitory_no_entry": "禁止驶入标志",
        "mandatory_direction": "指示方向标志",
        "pedestrian": "行人",
        "vehicle": "车辆",
        "bicycle": "非机动车",
        "zebra_crossing": "斑马线",
        "blank_sign": "空白标识牌",
        "error_sign": "异常标识牌",
    }
    for name, label in expected.items():
        assert LABEL_BY_NAME[name] == label
