"""检测结果分析模块：将原始检测结果转化为结构化分析报告。

报告包含：
  - 概览统计（目标数、告警数、平均置信度、覆盖率）
  - 类别分布（用于前端图表）
  - 告警说明（每种告警类别的语义解释与处置建议）
  - 处置建议（按告警严重程度排序）
  - 结构化文本摘要（可直接展示 / 导出）

设计原则：纯函数、无 I/O、无外部依赖，保证可测试性与 exe 离线运行稳定。
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .categories import LABEL_BY_NAME, WARNING_CLASSES

# ---------------------------------------------------------------------------
# 类别语义库：解释每个类别的含义 + 告警时的处置建议
# 键为类别名（与模型 names 一致），仅覆盖 WARNING_CLASSES 中的告警类别。
# 普通类别仅需给出中文名，无需建议。
# ---------------------------------------------------------------------------

# 告警类别说明与建议
WARNING_KNOWLEDGE: dict[str, dict[str, str]] = {
    "blank_sign": {
        "name": "空白标识牌",
        "description": "检测到表面空白、无有效图案的标识牌，可能是被遮挡、褪色、损坏或尚未安装完成。",
        "advice": "建议现场核查该标识牌，确认是否存在遮挡或老化脱落，及时补画或更换，避免误导驾驶员。",
    },
    "error_sign": {
        "name": "异常标识牌",
        "description": "检测到不符合规范、破损、倾倒或内容异常的标识牌，存在误导或安全隐患。",
        "advice": "建议立即派员复核并修复或更换该标识，必要时在修复前设置临时警示，防止引发交通事故。",
    },
}


@dataclass
class ClassDistribution:
    """单个类别的统计信息，供前端图表与列表复用。"""

    name: str
    label: str
    count: int
    is_warning: bool
    avg_confidence: float
    max_confidence: float


@dataclass
class AnalysisReport:
    """结构化分析报告。"""

    total: int
    warning_count: int
    normal_count: int
    avg_confidence: float
    warning_rate: float
    categories: list[ClassDistribution] = field(default_factory=list)
    warning_details: list[dict[str, Any]] = field(default_factory=list)
    suggestions: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    severity: str = "normal"  # normal / warning / critical


def _severity_of(warning_count: int, total: int) -> str:
    """根据告警比例给出整体严重度。"""
    if total == 0:
        return "normal"
    if warning_count >= 2:
        return "critical"
    if warning_count >= 1:
        return "warning"
    return "normal"


def _build_summary(total: int, warning_count: int, avg_conf: float, severity: str) -> str:
    """生成一段简洁、可读的中文摘要。"""
    if total == 0:
        return "本次检测未识别到任何目标，请确认图片或视频内容是否清晰、是否包含交通标识。"
    if warning_count == 0:
        return (
            f"本次检测共识别到 {total} 个交通标识，未发现异常标识，"
            f"平均置信度 {avg_conf * 100:.1f}%，整体状态良好。"
        )
    return (
        f"本次检测共识别到 {total} 个交通标识，其中 {warning_count} 个异常标识需重点关注，"
        f"平均置信度 {avg_conf * 100:.1f}%，建议尽快核查处置。"
    )


def build_analysis(detections: list[Any]) -> AnalysisReport:
    """由原始检测结果（Detection schema 或等价 dict 列表）构建分析报告。

    参数 detections 需包含：class_name、confidence、is_warning 字段。
    """
    items = detections or []
    total = len(items)
    warning_items = [d for d in items if getattr(d, "is_warning", False)]

    # 置信度统计
    confs = [float(getattr(d, "confidence", 0.0)) for d in items]
    avg_conf = round(sum(confs) / len(confs), 4) if confs else 0.0

    warning_count = len(warning_items)
    normal_count = total - warning_count
    warning_rate = round(warning_count / total, 4) if total else 0.0
    severity = _severity_of(warning_count, total)

    # 类别分布：按类别聚合
    counter: Counter[str] = Counter(getattr(d, "class_name", "unknown") for d in items)
    conf_by_class: dict[str, list[float]] = {}
    warning_by_class: dict[str, bool] = {}
    for d in items:
        name = getattr(d, "class_name", "unknown")
        conf_by_class.setdefault(name, []).append(float(getattr(d, "confidence", 0.0)))
        warning_by_class[name] = getattr(d, "is_warning", False) or warning_by_class.get(name, False)

    categories: list[ClassDistribution] = []
    for name, count in counter.most_common():
        is_warn = name in WARNING_CLASSES
        confs_cls = conf_by_class[name]
        categories.append(
            ClassDistribution(
                name=name,
                label=LABEL_BY_NAME.get(name, name),
                count=count,
                is_warning=is_warn,
                avg_confidence=round(sum(confs_cls) / len(confs_cls), 4),
                max_confidence=round(max(confs_cls), 4),
            )
        )

    # 告警详情：按类别聚合告警，附带语义与建议
    warning_details: list[dict[str, Any]] = []
    for name, count in Counter(getattr(d, "class_name", "unknown") for d in warning_items).most_common():
        knowledge = WARNING_KNOWLEDGE.get(name, {})
        warning_details.append(
            {
                "class_name": name,
                "label": knowledge.get("name", name),
                "count": count,
                "description": knowledge.get("description", "检测到异常标识，建议人工复核。"),
            }
        )

    # 处置建议
    suggestions: list[dict[str, Any]] = []
    for detail in warning_details:
        knowledge = WARNING_KNOWLEDGE.get(detail["class_name"], {})
        suggestions.append(
            {
                "class_name": detail["class_name"],
                "label": detail["label"],
                "advice": knowledge.get("advice", "建议人工复核该标识状态。"),
            }
        )

    summary = _build_summary(total, warning_count, avg_conf, severity)

    return AnalysisReport(
        total=total,
        warning_count=warning_count,
        normal_count=normal_count,
        avg_confidence=avg_conf,
        warning_rate=warning_rate,
        categories=categories,
        warning_details=warning_details,
        suggestions=suggestions,
        summary=summary,
        severity=severity,
    )


def report_to_dict(report: AnalysisReport) -> dict[str, Any]:
    """将分析报告序列化为可 JSON 化的 dict（供响应与图表使用）。"""
    return {
        "total": report.total,
        "warning_count": report.warning_count,
        "normal_count": report.normal_count,
        "avg_confidence": report.avg_confidence,
        "warning_rate": report.warning_rate,
        "severity": report.severity,
        "summary": report.summary,
        "categories": [
            {
                "name": c.name,
                "label": c.label,
                "count": c.count,
                "is_warning": c.is_warning,
                "avg_confidence": c.avg_confidence,
                "max_confidence": c.max_confidence,
            }
            for c in report.categories
        ],
        "warning_details": report.warning_details,
        "suggestions": report.suggestions,
    }
