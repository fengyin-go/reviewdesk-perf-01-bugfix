"""审查统计领域服务：审查趋势分析、问题分布统计、修复率追踪。

核心职责：
- 按统计周期汇总代码审查的结果分布
- 生成问题类型分布和修复比例的趋势数据
- 产出可视化 KPI 看板所需的统计数据
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ReviewStatService(BaseModuleService):
    MODULE = "review_stat"
    ENTITY = "审查统计"
    OPERATION_TERM = "生成统计"

    LIST_FIELDS = ["统计周期", "问题分布", "修复比例", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["统计周期", "问题分布", "修复比例"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成统计": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def trend_analysis(self) -> dict[str, Any]:
        """生成审查统计的趋势分析数据。"""
        rows = store.rows(self.MODULE)
        periods: list[dict[str, Any]] = []

        for row in rows:
            try:
                fix_rate = float(str(row.get("修复比例", "0")).replace("%", ""))
            except ValueError:
                fix_rate = 0
            periods.append({
                "period": row.get("统计周期", ""),
                "issue_distribution": row.get("问题分布", ""),
                "fix_rate": fix_rate,
                "status": row.get("status", ""),
            })

        periods.sort(key=lambda x: x["period"])

        avg_fix_rate = round(
            sum(p["fix_rate"] for p in periods) / max(len(periods), 1), 1
        )

        return {
            "total_periods": len(periods),
            "periods": periods,
            "avg_fix_rate": avg_fix_rate,
            "trend_direction": "上升" if len(periods) >= 2 and periods[-1]["fix_rate"] > periods[-2]["fix_rate"] else "稳定",
        }

    def issue_breakdown(self) -> dict[str, Any]:
        """按问题分布类型汇总问题数量。"""
        rows = store.rows(self.MODULE)
        categories: dict[str, int] = {}
        for row in rows:
            dist = str(row.get("问题分布", ""))
            for cat in dist.split(","):
                cat = cat.strip()
                if cat:
                    categories[cat] = categories.get(cat, 0) + 1
        return {
            "top_issues": sorted(categories.items(), key=lambda x: x[1], reverse=True)[:10],
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["trend"] = self.trend_analysis()
        base["breakdown"] = self.issue_breakdown()
        return base