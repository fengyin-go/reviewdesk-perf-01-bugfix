"""修复建议领域服务：代码修复方案生成、变更影响评估、建议与问题关联。

核心职责：
- 根据问题编号生成修复建议（方案+预计影响）
- 维护修复建议与问题标注的关联关系
- 评估修复变更的影响范围和风险等级
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class FixSuggestService(BaseModuleService):
    MODULE = "fix_suggest"
    ENTITY = "修复建议"
    OPERATION_TERM = "生成建议"

    LIST_FIELDS = ["问题编号", "修复方案", "预计影响", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["问题编号", "修复方案", "预计影响"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成建议": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def suggest_for_issue(self, issue_id: str) -> dict[str, Any] | None:
        """查找指定问题编号的修复建议。"""
        rows = store.rows(self.MODULE)
        for row in rows:
            if str(row.get("问题编号", "")) == issue_id:
                return {
                    "suggest_id": row["id"],
                    "issue_id": issue_id,
                    "fix_plan": row.get("修复方案", ""),
                    "estimated_impact": row.get("预计影响", ""),
                    "status": row.get("status", ""),
                    "owner": row.get("负责人", ""),
                }
        return None

    def impact_analysis(self) -> dict[str, Any]:
        """汇总修复建议的影响分析摘要。"""
        rows = store.rows(self.MODULE)
        high_impact = 0
        low_impact = 0
        by_status: dict[str, int] = {}

        for row in rows:
            impact = str(row.get("预计影响", ""))
            if "高" in impact or "block" in impact.lower():
                high_impact += 1
            else:
                low_impact += 1
            status = str(row.get("status", ""))
            by_status[status] = by_status.get(status, 0) + 1

        return {
            "total_suggestions": len(rows),
            "high_impact_count": high_impact,
            "low_impact_count": low_impact,
            "confirmed_suggestions": by_status.get("已确认", 0),
            "fix_adoption_rate": round(
                by_status.get("已确认", 0) / max(len(rows), 1) * 100, 1
            ),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["impact"] = self.impact_analysis()
        return base