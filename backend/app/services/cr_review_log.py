"""审查记录领域服务：审查会话登记、审查人员工作负载、合规通过率追踪。

核心职责：
- 登记每一轮代码审查的编号、人员、日期和结果
- 聚合审查人员的工作量统计和通过率趋势
- 提供审查记录供合规审计和统计看板查询
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class CrReviewLogService(BaseModuleService):
    MODULE = "cr_review_log"
    ENTITY = "审查记录"
    OPERATION_TERM = "登记审查"

    LIST_FIELDS = ["审查编号", "审查人员", "审查日期", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["审查编号", "审查人员", "审查日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记审查": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def reviewer_workload(self) -> dict[str, Any]:
        """统计各审查人员的工作量分布。"""
        rows = store.rows(self.MODULE)
        workload: dict[str, int] = {}
        daily_reviews: dict[str, int] = {}

        for row in rows:
            reviewer = str(row.get("审查人员", "未知"))
            date = str(row.get("审查日期", ""))[:10]
            workload[reviewer] = workload.get(reviewer, 0) + 1
            daily_reviews[date] = daily_reviews.get(date, 0) + 1

        return {
            "total_reviews": len(rows),
            "unique_reviewers": len(workload),
            "by_reviewer": dict(sorted(workload.items(), key=lambda x: x[1], reverse=True)),
            "daily_reviews": dict(sorted(daily_reviews.items())),
            "avg_reviews_per_day": round(len(rows) / max(len(daily_reviews), 1), 1),
        }

    def pass_rate(self) -> dict[str, Any]:
        """计算审查通过率。"""
        rows = store.rows(self.MODULE)
        confirmed = sum(1 for r in rows if r.get("status") == "已确认")
        total = max(len(rows), 1)
        return {
            "total": len(rows),
            "confirmed": confirmed,
            "pass_rate": round(confirmed / total * 100, 1),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["workload"] = self.reviewer_workload()
        base["pass_rate"] = self.pass_rate()
        return base