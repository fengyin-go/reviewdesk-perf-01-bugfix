"""严重度分级领域服务：问题严重度自动判定、分级标准维护、响应时限 SLA。

核心职责：
- 定义和维护代码问题的严重度分级（阻断/严重/警告/建议）
- 按问题类别和影响范围自动判定严重度
- 管理各级别的响应时限 SLA
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store
from app.code_review_engine import SeverityLevel, SEVERITY_PRESET


class SeverityService(BaseModuleService):
    MODULE = "severity"
    ENTITY = "严重度分级"
    OPERATION_TERM = "发布分级"

    LIST_FIELDS = ["分级名称", "判定标准", "响应时限", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["分级名称", "判定标准", "响应时限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布分级": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def classify_issue(self, category: str) -> dict[str, Any]:
        """根据问题类别自动判定严重度等级。"""
        preset = SEVERITY_PRESET.get(category)
        if preset:
            level, weight = preset
            return {
                "category": category,
                "severity": level.value,
                "weight": weight,
                "sla_hours": self._sla_for_level(level),
                "preset": True,
            }
        return {
            "category": category,
            "severity": SeverityLevel.SUGGESTION.value,
            "weight": 0.1,
            "sla_hours": 168,
            "preset": False,
        }

    def _sla_for_level(self, level: SeverityLevel) -> int:
        """各级严重度对应的响应时限（小时）。"""
        sla_map = {
            SeverityLevel.BLOCKER: 4,
            SeverityLevel.CRITICAL: 24,
            SeverityLevel.WARNING: 72,
            SeverityLevel.SUGGESTION: 168,
        }
        return sla_map.get(level, 168)

    def severity_matrix(self) -> dict[str, Any]:
        """生成完整的严重度判定矩阵。"""
        rows = store.rows(self.MODULE)
        custom_severities = {}
        for row in rows:
            name = str(row.get("分级名称", ""))
            criteria = str(row.get("判定标准", ""))
            sla = str(row.get("响应时限", ""))
            if name and row.get("status") == "已确认":
                custom_severities[name] = {"criteria": criteria, "sla": sla}

        return {
            "preset_severity_levels": {level.value: self._sla_for_level(level) for level in SeverityLevel},
            "preset_categories": {
                cat: {"level": level.value, "weight": weight}
                for cat, (level, weight) in SEVERITY_PRESET.items()
            },
            "custom_severities": custom_severities,
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["severity_matrix"] = self.severity_matrix()
        return base