"""审查规则领域服务：规则模式匹配引擎、自定义规则编纂、规则激活与退休。

核心职责：
- 管理自定义审查规则的登记、发布、回退生命周期
- 将登记规则转换为审查引擎可用的 NormRule 对象
- 按适用语言和分类检索规则集
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store
from app.code_review_engine import NormRule, BUILTIN_RULES


class ReviewRuleService(BaseModuleService):
    MODULE = "review_rule"
    ENTITY = "审查规则"
    OPERATION_TERM = "发布规则"

    LIST_FIELDS = ["规则名称", "适用语言", "规则说明", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["规则名称", "适用语言", "规则说明"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布规则": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def get_active_rules(self, language: str | None = None) -> list[dict[str, Any]]:
        """获取当前生效的所有审查规则，可选择按语言过滤。"""
        rows = store.rows(self.MODULE)
        active = [r for r in rows if r.get("status") == "已确认"]
        rules = []
        for row in active:
            rule_lang = str(row.get("适用语言", "python"))
            if language and language not in rule_lang:
                continue
            rules.append({
                "rule_id": f"C{row['id']:04d}",
                "rule_name": row.get("规则名称", ""),
                "language": rule_lang,
                "description": row.get("规则说明", ""),
                "status": "已确认",
            })
        # 追加内置规则
        for builtin in BUILTIN_RULES:
            if language and language not in builtin.applicable_languages:
                continue
            rules.append({
                "rule_id": builtin.rule_id,
                "rule_name": builtin.name,
                "language": ",".join(builtin.applicable_languages),
                "description": builtin.description,
                "category": builtin.category,
                "severity": builtin.severity_preset.value,
                "status": "builtin",
            })
        return rules

    def convert_to_norm_rule(self, entry_id: int) -> NormRule | None:
        """将登记的规则记录转换为审查引擎可用的 NormRule 对象。"""
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None
        from app.code_review_engine import SeverityLevel
        severity_map = {
            "阻断": SeverityLevel.BLOCKER, "严重": SeverityLevel.CRITICAL,
            "警告": SeverityLevel.WARNING, "建议": SeverityLevel.SUGGESTION,
        }
        return NormRule(
            rule_id=f"CUSTOM_{entry_id}",
            name=str(entry.get("规则名称", "")),
            category="custom",
            description=str(entry.get("规则说明", "")),
            pattern="",
            severity_preset=severity_map.get(str(entry.get("生效版本", "")), SeverityLevel.WARNING),
        )

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["active_rules"] = self.get_active_rules()
        base["builtin_rules_count"] = len(BUILTIN_RULES)
        return base