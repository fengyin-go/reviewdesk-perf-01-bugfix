"""操作日志领域服务：审查操作审计追踪、用户行为记录、变更历史查询。

核心职责：
- 记录审查系统中的用户操作行为（用户、模块、时间）
- 提供操作日志的查询和审计追踪
- 维护操作记录的完整性和可追溯性
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class CrAuditLogService(BaseModuleService):
    MODULE = "cr_audit_log"
    ENTITY = "操作日志"
    OPERATION_TERM = "写入日志"

    LIST_FIELDS = ["操作用户", "操作模块", "操作时间", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["操作用户", "操作模块", "操作时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"写入日志": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def user_activity(self) -> dict[str, Any]:
        """按用户聚合操作活跃度。"""
        rows = store.rows(self.MODULE)
        by_user: dict[str, int] = {}
        by_module: dict[str, int] = {}
        by_date: dict[str, int] = {}

        for row in rows:
            user = str(row.get("操作用户", "未知"))
            module = str(row.get("操作模块", "未知"))
            date = str(row.get("操作时间", ""))[:10]

            by_user[user] = by_user.get(user, 0) + 1
            by_module[module] = by_module.get(module, 0) + 1
            if date:
                by_date[date] = by_date.get(date, 0) + 1

        return {
            "total_operations": len(rows),
            "unique_users": len(by_user),
            "unique_modules": len(by_module),
            "most_active_users": sorted(by_user.items(), key=lambda x: x[1], reverse=True)[:5],
            "most_used_modules": sorted(by_module.items(), key=lambda x: x[1], reverse=True)[:5],
            "daily_activity": dict(sorted(by_date.items())),
        }

    def audit_trail(self, user: str | None = None, module: str | None = None) -> list[dict[str, Any]]:
        """按用户或模块过滤审计追踪记录。"""
        rows = store.rows(self.MODULE)
        trail = []
        for row in rows:
            if user and str(row.get("操作用户", "")) != user:
                continue
            if module and str(row.get("操作模块", "")) != module:
                continue
            trail.append({
                "id": row["id"],
                "user": row.get("操作用户", ""),
                "module": row.get("操作模块", ""),
                "timestamp": row.get("操作时间", ""),
                "status": row.get("status", ""),
            })
        return sorted(trail, key=lambda x: x["timestamp"], reverse=True)

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["activity"] = self.user_activity()
        return base