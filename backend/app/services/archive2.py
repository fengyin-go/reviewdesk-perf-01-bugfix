"""归档管理领域服务：审查结果归档、合规历史查询、档案生命周期。

核心职责：
- 管理审查结果的归档操作（编号、日期、范围）
- 提供历史归档记录的查询和检索
- 维护归档记录的完整生命周期
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class Archive2Service(BaseModuleService):
    MODULE = "archive2"
    ENTITY = "归档管理"
    OPERATION_TERM = "确认归档"

    LIST_FIELDS = ["归档编号", "归档日期", "审查范围", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["归档编号", "归档日期", "审查范围"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认归档": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def archive_timeline(self) -> list[dict[str, Any]]:
        """按归档日期生成时间线。"""
        rows = store.rows(self.MODULE)
        timeline = []
        for row in rows:
            timeline.append({
                "archive_id": row.get("归档编号", ""),
                "date": row.get("归档日期", ""),
                "scope": row.get("审查范围", ""),
                "status": row.get("status", ""),
                "owner": row.get("负责人", ""),
            })
        return sorted(timeline, key=lambda x: x["date"], reverse=True)

    def scope_coverage(self) -> dict[str, Any]:
        """统计已归档的审查范围覆盖。"""
        rows = store.rows(self.MODULE)
        scopes: dict[str, int] = {}
        for row in rows:
            scope = str(row.get("审查范围", ""))
            scopes[scope] = scopes.get(scope, 0) + 1
        return {
            "unique_scopes": len(scopes),
            "scope_list": dict(sorted(scopes.items(), key=lambda x: x[1], reverse=True)),
        }

    def archive_stats(self) -> dict[str, Any]:
        """归档统计摘要。"""
        rows = store.rows(self.MODULE)
        archived = sum(1 for r in rows if r.get("status") == "已确认")
        return {
            "total_archives": len(rows),
            "archived_count": archived,
            "pending_count": len(rows) - archived,
            "completion_rate": round(archived / max(len(rows), 1) * 100, 1),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["timeline"] = self.archive_timeline()
        base["coverage"] = self.scope_coverage()
        base["stats"] = self.archive_stats()
        return base