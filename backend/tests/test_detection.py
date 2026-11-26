"""单元测试：mock repository，保持快速；不依赖真实模型。"""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from app.config import get_settings
from app.detection.repository import RawDetection, YoloRepository
from app.detection.service import DetectionService


@pytest.fixture
def image_bytes() -> bytes:
    image = Image.new("RGB", (64, 64), color=(255, 255, 255))
    import io

    buf = io.BytesIO()
    image.save(buf, format="JPEG")
    return buf.getvalue()


def test_blank_sign_is_marked_as_warning(monkeypatch, image_bytes):
    monkeypatch.setattr(
        "app.detection.service.repository.detect",
        lambda _bytes, tta=False: ([RawDetection(18, "blank_sign", 0.93, (1, 2, 30, 40))], 12.5),
    )
    result = DetectionService().detect_image(image_bytes)
    detection = result["detections"][0]
    assert result["warning_count"] == 1
    assert detection.is_warning is True
    assert detection.class_name == "blank_sign"
    assert detection.label == "空白标识牌"
    assert detection.group == "sign"


def test_normal_sign_is_not_warning(monkeypatch, image_bytes):
    monkeypatch.setattr(
        "app.detection.service.repository.detect",
        lambda _bytes, tta=False: ([RawDetection(0, "speed_limit_20", 0.88, (1, 2, 30, 40))], 10.0),
    )
    result = DetectionService().detect_image(image_bytes)
    detection = result["detections"][0]
    assert result["warning_count"] == 0
    assert detection.is_warning is False
    assert detection.label == "限速20标志"
    assert detection.group == "sign"


def test_road_element_gets_road_group_and_label(monkeypatch, image_bytes):
    monkeypatch.setattr(
        "app.detection.service.repository.detect",
        lambda _bytes, tta=False: ([RawDetection(21, "vehicle", 0.75, (1, 2, 40, 50))], 9.0),
    )
    result = DetectionService().detect_image(image_bytes)
    detection = result["detections"][0]
    assert detection.is_warning is False
    assert detection.label == "车辆"
    assert detection.group == "road"


def test_unknown_class_name_falls_back_to_raw_name(monkeypatch, image_bytes):
    monkeypatch.setattr(
        "app.detection.service.repository.detect",
        lambda _bytes, tta=False: ([RawDetection(99, "custom_sign", 0.5, (0, 0, 10, 10))], 5.0),
    )
    result = DetectionService().detect_image(image_bytes)
    detection = result["detections"][0]
    assert detection.is_warning is False
    assert detection.label == "custom_sign"
    assert detection.group == "sign"


class _FakeResult:
    """模拟 ultralytics Results：无框，仅用于校验 predict 参数透传。"""

    names: dict = {}
    boxes: list = []


class _FakeModel:
    """模拟 YOLO 模型：记录 predict 收到的关键字参数。"""

    def __init__(self) -> None:
        self.predict_kwargs: dict | None = None

    def predict(self, source=None, **kwargs) -> list[_FakeResult]:
        self.predict_kwargs = kwargs
        return [_FakeResult()]


def test_detect_forwards_tta_and_nms_params(image_bytes):
    """verify: detect() 把 tta/augment 与 agnostic_nms/max_det 透传给原生 predict。"""
    repo = YoloRepository()
    fake = _FakeModel()
    repo._model = fake

    detections, _ = repo.detect(image_bytes, tta=True)

    assert detections == []
    assert fake.predict_kwargs is not None
    assert fake.predict_kwargs["augment"] is True
    assert fake.predict_kwargs["agnostic_nms"] is get_settings().agnostic_nms
    assert fake.predict_kwargs["max_det"] == get_settings().max_det


def test_detect_defaults_to_no_tta(image_bytes):
    """verify: 默认 tta=False 且配置关闭时 augment=False。"""
    repo = YoloRepository()
    fake = _FakeModel()
    repo._model = fake

    repo.detect(image_bytes)

    assert fake.predict_kwargs is not None
    assert fake.predict_kwargs["augment"] is False
