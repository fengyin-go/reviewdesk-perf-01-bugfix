"""审查批次领域服务：批次调度编排、仓库范围收敛、审查生命周期控制。

核心职责：
- 管理审查批次的创建、启动和完成流程
- 按仓库范围和进入日期规划审查计划
- 协调多仓库并行审查的批次调度
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ReviewBatch2Service(BaseModuleService):
    MODULE = "review_batch2"
    ENTITY = "审查批次"
    OPERATION_TERM = "启动批次"

    LIST_FIELDS = ["批次编号", "进入日期", "仓库范围", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["批次编号", "进入日期", "仓库范围"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"启动批次": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def batch_schedule(self) -> dict[str, Any]:
        """获取批次的调度状态摘要。"""
        rows = store.rows(self.MODULE)
        by_status: dict[str, int] = {}
        by_date: dict[str, int] = {}

        for row in rows:
            by_status[row.get("status", "未知")] = by_status.get(row.get("status", "未知"), 0) + 1
            date = str(row.get("进入日期", ""))[:10]
            if date:
                by_date[date] = by_date.get(date, 0) + 1

        active = by_status.get("已确认", 0)
        pending = by_status.get("待确认", 0) + by_status.get("草稿", 0)

        return {
            "total_batches": len(rows),
            "active_batches": active,
            "pending_batches": pending,
            "schedule_by_date": dict(sorted(by_date.items())),
            "completion_rate": round(active / max(len(rows), 1) * 100, 1),
        }

    def repo_coverage(self) -> dict[str, Any]:
        """计算仓库范围覆盖情况。"""
        rows = store.rows(self.MODULE)
        repos: set[str] = set()
        for row in rows:
            repo_scope = str(row.get("仓库范围", ""))
            for repo in repo_scope.split(","):
                repo = repo.strip()
                if repo:
                    repos.add(repo)
        return {
            "unique_repos_covered": len(repos),
            "repo_list": sorted(repos),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["schedule"] = self.batch_schedule()
        base["coverage"] = self.repo_coverage()
        return base