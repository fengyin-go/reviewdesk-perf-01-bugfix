"""问题标注领域服务：问题行级定位、类型归类、关联规则反向追踪。

核心职责：
- 管理代码审查中发现的问题标注（文件路径+行号范围+问题类型）
- 按问题类型聚合统计，生成问题分布热力图数据
- 关联标注问题到触发它的审查规则
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class IssueMarkService(BaseModuleService):
    MODULE = "issue_mark"
    ENTITY = "问题标注"
    OPERATION_TERM = "标注问题"

    LIST_FIELDS = ["文件路径", "行号范围", "问题类型", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["文件路径", "行号范围", "问题类型"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"标注问题": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def issue_distribution(self) -> dict[str, Any]:
        """按问题类型和文件路径生成问题分布统计。"""
        rows = store.rows(self.MODULE)
        by_type: dict[str, int] = {}
        by_file: dict[str, int] = {}
        by_status: dict[str, int] = {}

        for row in rows:
            issue_type = str(row.get("问题类型", "未分类"))
            file_path = str(row.get("文件路径", "未知"))
            status = str(row.get("status", ""))

            by_type[issue_type] = by_type.get(issue_type, 0) + 1
            by_file[file_path] = by_file.get(file_path, 0) + 1
            by_status[status] = by_status.get(status, 0) + 1

        return {
            "total_issues": len(rows),
            "by_type": dict(sorted(by_type.items(), key=lambda x: x[1], reverse=True)),
            "by_file": dict(sorted(by_file.items(), key=lambda x: x[1], reverse=True)),
            "by_status": by_status,
            "confirmed_issues": by_status.get("已确认", 0),
            "unresolved_issues": by_status.get("草稿", 0) + by_status.get("待确认", 0),
        }

    def get_issues_for_file(self, file_path: str) -> list[dict[str, Any]]:
        """获取指定文件的所有标注问题。"""
        rows = store.rows(self.MODULE)
        return [r for r in rows if str(r.get("文件路径", "")) == file_path]

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["distribution"] = self.issue_distribution()
        return base