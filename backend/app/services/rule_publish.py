"""规则发布领域服务：规则审核流程、发布回退控制、规则生效范围。

核心职责：
- 管理审查规则的发布流程（发布说明、审核人员、回退版本）
- 控制规则从草稿到发布的生命周期
- 维护规则变更的发布历史和回退能力
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class RulePublishService(BaseModuleService):
    MODULE = "rule_publish"
    ENTITY = "规则发布"
    OPERATION_TERM = "确认发布"

    LIST_FIELDS = ["发布说明", "审核人员", "回退版本", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["发布说明", "审核人员", "回退版本"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认发布": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry, message = super()._run_action(entry_id, action)
        if entry is not None and action == "确认发布":
            # 发布确认后切换当前生效规则版本；此后受理的审查按新版本登记，
            # 此前已受理的审查仍归属其受理时实际使用的版本。
            version = str(entry.get("生效版本") or "").strip()
            if version:
                store.set_kv("current_rule_version", version)
        return entry, message

    def release_history(self) -> list[dict[str, Any]]:
        """获取规则发布历史记录。"""
        rows = store.rows(self.MODULE)
        history = []
        for row in rows:
            history.append({
                "publish_id": row["id"],
                "description": row.get("发布说明", ""),
                "reviewer": row.get("审核人员", ""),
                "rollback_version": row.get("回退版本", ""),
                "owner": row.get("负责人", ""),
                "status": row.get("status", ""),
            })
        return history

    def release_summary(self) -> dict[str, Any]:
        """发布状态摘要。"""
        rows = store.rows(self.MODULE)
        by_status: dict[str, int] = {}
        for row in rows:
            by_status[row.get("status", "未知")] = by_status.get(row.get("status", "未知"), 0) + 1

        return {
            "total_releases": len(rows),
            "published": by_status.get("已确认", 0),
            "draft": by_status.get("草稿", 0),
            "rolled_back": by_status.get("已撤回", 0),
            "pending_review": by_status.get("待确认", 0),
        }

    def rollback_targets(self) -> list[dict[str, Any]]:
        """列出可回退的已发布版本。"""
        rows = store.rows(self.MODULE)
        published = [r for r in rows if r.get("status") == "已确认"]
        return [{
            "publish_id": r["id"],
            "description": r.get("发布说明", ""),
            "rollback_to": r.get("回退版本", ""),
        } for r in published]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["history"] = self.release_history()
        base["summary"] = self.release_summary()
        base["rollback"] = self.rollback_targets()
        return base