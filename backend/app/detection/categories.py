"""类别体系单一事实来源。

本模块集中维护「类别 id / 英文名 / 中文名 / 分组 / 是否告警」的唯一映射，
repository、service、analysis、prepare_dataset 与前端均由本模块驱动，避免多处
各写一份映射导致漂移。

类别 id 以 `CLASS_NAMES` 的列表顺序为唯一标准，`training/configs/data.yaml` 必须
与之一致（训练 / 推理对齐）。
"""
from __future__ import annotations

from dataclasses import dataclass

# 分组常量：标识（交通标志）与道路元素
GROUP_SIGN = "sign"
GROUP_ROAD = "road"


@dataclass(frozen=True)
class Category:
    """单个检测类别的完整元数据。"""

    id: int
    name: str
    label: str
    group: str  # "sign" | "road"
    is_warning: bool


# 按 id 顺序排列的 28 类定义：(name, label, group, is_warning)
_CATEGORY_ROWS: tuple[tuple[str, str, str, bool], ...] = (
    # ---- 交通标识（sign，id 0~19） ----
    ("speed_limit_20", "限速20标志", GROUP_SIGN, False),
    ("speed_limit_30", "限速30标志", GROUP_SIGN, False),
    ("speed_limit_50", "限速50标志", GROUP_SIGN, False),
    ("speed_limit_60", "限速60标志", GROUP_SIGN, False),
    ("speed_limit_80", "限速80标志", GROUP_SIGN, False),
    ("speed_limit_100", "限速100标志", GROUP_SIGN, False),
    ("speed_limit_120", "限速120标志", GROUP_SIGN, False),
    ("prohibitory_no_entry", "禁止驶入标志", GROUP_SIGN, False),
    ("prohibitory_no_parking", "禁止停车标志", GROUP_SIGN, False),
    ("prohibitory_no_overtaking", "禁止超车标志", GROUP_SIGN, False),
    ("warning_curve", "弯道/危险警告标志", GROUP_SIGN, False),
    ("warning_pedestrian", "注意行人警告标志", GROUP_SIGN, False),
    ("mandatory_direction", "指示方向标志", GROUP_SIGN, False),
    ("pedestrian_crossing", "人行横道标志", GROUP_SIGN, False),
    ("stop", "停车让行标志", GROUP_SIGN, False),
    ("yield", "减速让行标志", GROUP_SIGN, False),
    ("roundabout", "环岛标志", GROUP_SIGN, False),
    ("other_sign", "其他标识", GROUP_SIGN, False),
    ("blank_sign", "空白标识牌", GROUP_SIGN, True),
    ("error_sign", "异常标识牌", GROUP_SIGN, True),
    # ---- 道路元素（road，id 20~27） ----
    ("pedestrian", "行人", GROUP_ROAD, False),
    ("vehicle", "车辆", GROUP_ROAD, False),
    ("bicycle", "非机动车", GROUP_ROAD, False),
    ("zebra_crossing", "斑马线", GROUP_ROAD, False),
    ("traffic_light_red", "红灯", GROUP_ROAD, False),
    ("traffic_light_green", "绿灯", GROUP_ROAD, False),
    ("traffic_light_yellow", "黄灯", GROUP_ROAD, False),
    ("traffic_light_off", "熄灭红绿灯", GROUP_ROAD, False),
)

CATEGORIES: tuple[Category, ...] = tuple(
    Category(id=index, name=name, label=label, group=group, is_warning=is_warning)
    for index, (name, label, group, is_warning) in enumerate(_CATEGORY_ROWS)
)

# 按 id 顺序排列的类别名列表，供 data.yaml 对齐与 CLASS_TO_ID 派生。
CLASS_NAMES: list[str] = [category.name for category in CATEGORIES]

# 仅 blank_sign / error_sign 进入告警体系，其余（含新细分标识与道路元素）均为普通目标。
WARNING_CLASSES: frozenset[str] = frozenset(
    category.name for category in CATEGORIES if category.is_warning
)

# name -> 中文名
LABEL_BY_NAME: dict[str, str] = {category.name: category.label for category in CATEGORIES}

# name -> 分组
GROUP_BY_NAME: dict[str, str] = {category.name: category.group for category in CATEGORIES}
