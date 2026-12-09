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

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, f"缺少必填字段：{'、'.join(missing)}"

        review_no = str(values.get("审查编号") or "").strip()
        rows = store.rows(self.MODULE)

        # 幂等：同一审查编号重复登记不产生第二件记录，直接返回原登记。
        existing = next(
            (row for row in rows if str(row.get("审查编号", "")).strip() == review_no),
            None,
        )
        if existing is not None:
            return existing, None

        # 只接受服务端实际受理过的审查编号；未受理的编号不新增草稿。
        intake = store.get_intake(review_no)
        if intake is None:
            return None, f"审查编号 {review_no} 未实际受理，不能登记审查记录"

        entry = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["审查编号"] = review_no
        if not str(entry.get("登记编号") or "").strip():
            entry["登记编号"] = review_no
        # 生效版本以受理回执中实际使用的规则版本为准，登记时不可改写。
        entry["生效版本"] = str(intake.get("rule_version") or entry.get("生效版本") or "")
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, None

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