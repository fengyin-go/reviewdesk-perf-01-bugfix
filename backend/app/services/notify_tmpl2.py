"""通知模板领域服务：审查通知模板管理、触发条件配置、消息生成。

核心职责：
- 管理代码审查的通知消息模板（名称、类型、触发条件）
- 根据审查事件自动生成通知消息
- 维护模板的发布和回退状态
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class NotifyTmpl2Service(BaseModuleService):
    MODULE = "notify_tmpl2"
    ENTITY = "通知模板"
    OPERATION_TERM = "发布模板"

    LIST_FIELDS = ["模板名称", "通知类型", "触发条件", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["模板名称", "通知类型", "触发条件"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布模板": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def get_template_by_type(self, notify_type: str) -> dict[str, Any] | None:
        """根据通知类型查找生效的模板。"""
        rows = store.rows(self.MODULE)
        for row in rows:
            if str(row.get("通知类型", "")) == notify_type and row.get("status") == "已确认":
                return {
                    "template_id": row["id"],
                    "name": row.get("模板名称", ""),
                    "type": notify_type,
                    "trigger_conditions": row.get("触发条件", ""),
                    "content_template": f"[代码审查通知] {row.get('模板名称', '')} - {row.get('触发条件', '')}",
                }
        return None

    def available_notify_types(self) -> list[dict[str, Any]]:
        """列出所有可用的通知类型及其模板。"""
        rows = store.rows(self.MODULE)
        types: dict[str, dict] = {}

        for row in rows:
            notify_type = str(row.get("通知类型", ""))
            if notify_type not in types:
                types[notify_type] = {
                    "type": notify_type,
                    "total_templates": 0,
                    "active_templates": 0,
                }
            types[notify_type]["total_templates"] += 1
            if row.get("status") == "已确认":
                types[notify_type]["active_templates"] += 1

        return sorted(types.values(), key=lambda x: x["type"])

    def generate_notification(self, trigger_type: str, context: dict[str, str]) -> dict[str, str]:
        """根据触发类型和上下文生成通知消息。"""
        template = self.get_template_by_type(trigger_type)
        base = {
            "title": "代码审查通知",
            "type": trigger_type,
            "timestamp": "",
        }
        if template:
            base["title"] = template["name"]
            base["content"] = template["content_template"]
        else:
            base["content"] = f"触发条件：{trigger_type}，请及时处理。"
        return base

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["notify_types"] = self.available_notify_types()
        return base