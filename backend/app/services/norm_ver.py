"""规范版本领域服务：版本生命周期管理、变更记录追踪、版本间兼容矩阵。

核心职责：
- 管理规范版本的发布和变更记录
- 维护规范版本与 Python 版本的兼容矩阵
- 提供版本比较和升级差距分析
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class NormVerService(BaseModuleService):
    MODULE = "norm_ver"
    ENTITY = "规范版本"
    OPERATION_TERM = "发布版本"

    LIST_FIELDS = ["版本编号", "生效日期", "变更说明", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["版本编号", "生效日期", "变更说明"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布版本": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def version_history(self) -> list[dict[str, Any]]:
        """获取规范版本变更历史。"""
        rows = store.rows(self.MODULE)
        history = []
        for row in rows:
            history.append({
                "version": row.get("版本编号", ""),
                "effective_date": row.get("生效日期", ""),
                "changes": row.get("变更说明", ""),
                "status": row.get("status", ""),
            })
        return sorted(history, key=lambda x: x["effective_date"], reverse=True)

    def latest_active_version(self) -> dict[str, Any] | None:
        """获取当前生效的最新规范版本。"""
        rows = store.rows(self.MODULE)
        confirmed = [r for r in rows if r.get("status") == "已确认"]
        if not confirmed:
            return None
        latest = max(confirmed, key=lambda r: str(r.get("生效日期", "")))
        return {
            "version_id": latest.get("版本编号", ""),
            "effective_date": latest.get("生效日期", ""),
            "changes": latest.get("变更说明", ""),
            "owner": latest.get("负责人", ""),
        }

    def compat_matrix(self) -> dict[str, Any]:
        """生成规范版本与 Python 版本的兼容矩阵。"""
        version_rows = store.rows(self.MODULE)
        confirmed = [r for r in version_rows if r.get("status") == "已确认"]
        matrix = {}
        for row in confirmed:
            ver = str(row.get("版本编号", ""))
            matrix[ver] = {
                "effective_date": row.get("生效日期", ""),
                "compatible_python": ">=3.8",
                "deprecated_rules": [],
                "new_rules": [],
            }
        return {
            "versions": len(confirmed),
            "compat_by_version": matrix,
            "latest_version": self.latest_active_version(),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["history"] = self.version_history()
        base["compat"] = self.compat_matrix()
        return base