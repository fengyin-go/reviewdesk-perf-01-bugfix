"""规范字典领域服务：规范分类树、规则条目映射、规范-规则双向索引。

核心职责：
- 维护规范名称到审查规则的映射关系
- 按适用范围和严重等级检索规范条目
- 提供规范字典给审查引擎做规则匹配
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class NormDictService(BaseModuleService):
    MODULE = "norm_dict"
    ENTITY = "规范字典"
    OPERATION_TERM = "发布规范"

    LIST_FIELDS = ["规范名称", "适用范围", "严重等级", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["规范名称", "适用范围", "严重等级"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"发布规范": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def resolve_rule_mapping(self, norm_name: str) -> dict[str, Any]:
        """根据规范名查找适用的审查规则映射。"""
        rows = store.rows(self.MODULE)
        for row in rows:
            if str(row.get("规范名称", "")) == norm_name:
                scope = str(row.get("适用范围", "全部"))
                severity = str(row.get("严重等级", "警告"))
                return {
                    "norm_id": row["id"],
                    "norm_name": norm_name,
                    "scope": scope,
                    "default_severity": severity,
                    "mapped_rules": self._infer_rules_from_scope(scope, severity),
                }
        return {"norm_name": norm_name, "found": False}

    @staticmethod
    def _infer_rules_from_scope(scope: str, severity: str) -> list[dict[str, str]]:
        """根据规范适用范围推断匹配的审查规则集。"""
        scope_rules_map = {
            "安全": [
                {"rule_id": "R001", "rule_name": "禁止使用 eval"},
                {"rule_id": "R002", "rule_name": "SQL 注入防护"},
                {"rule_id": "R009", "rule_name": "硬编码密钥检查"},
            ],
            "代码质量": [
                {"rule_id": "R004", "rule_name": "函数复杂度限制"},
                {"rule_id": "R007", "rule_name": "异常处理规范"},
                {"rule_id": "R008", "rule_name": "资源关闭检查"},
            ],
            "风格规范": [
                {"rule_id": "R005", "rule_name": "命名规范检查"},
                {"rule_id": "R006", "rule_name": "函数文档要求"},
                {"rule_id": "R010", "rule_name": "导入顺序规范"},
            ],
            "可靠性": [
                {"rule_id": "R003", "rule_name": "空指针检查"},
                {"rule_id": "R008", "rule_name": "资源关闭检查"},
            ],
        }
        for key, rules in scope_rules_map.items():
            if key in scope:
                return [{**r, "severity": severity} for r in rules]
        return []

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        active_norms = [r for r in rows if r.get("status") == "已确认"]
        base["active_norm_count"] = len(active_norms)
        base["norm_names"] = [r.get("规范名称") for r in active_norms]
        base["scope_coverage"] = list(set(r.get("适用范围") for r in active_norms))
        return base