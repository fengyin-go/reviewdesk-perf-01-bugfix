"""合规检查领域服务：规范合规验证、检查项执行引擎、合规报告生成。

核心职责：
- 对代码执行规范合规性检查，比对代码特征与规范要求
- 管理检查项名称、合规结果和检查日期的登记
- 生成合规检查报告和未通过项清单
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class Compliance2Service(BaseModuleService):
    MODULE = "compliance2"
    ENTITY = "合规检查"
    OPERATION_TERM = "提交检查"

    LIST_FIELDS = ["检查项名称", "合规结果", "检查日期", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["检查项名称", "合规结果", "检查日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交检查": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def compliance_summary(self) -> dict[str, Any]:
        """汇总合规检查结果。"""
        rows = store.rows(self.MODULE)
        passed = 0
        failed = 0
        by_item: dict[str, dict[str, int]] = {}

        for row in rows:
            item = str(row.get("检查项名称", ""))
            result = str(row.get("合规结果", ""))
            if "通过" in result or "合规" in result or "pass" in result.lower():
                passed += 1
                by_item.setdefault(item, {"passed": 0, "failed": 0})["passed"] += 1
            else:
                failed += 1
                by_item.setdefault(item, {"passed": 0, "failed": 0})["failed"] += 1

        return {
            "total_checks": len(rows),
            "passed": passed,
            "failed": failed,
            "pass_rate": round(passed / max(len(rows), 1) * 100, 1),
            "by_check_item": by_item,
            "failed_items": [
                {"item": item, "count": stats["failed"]}
                for item, stats in by_item.items()
                if stats["failed"] > 0
            ],
        }

    def check_gap_analysis(self) -> dict[str, Any]:
        """分析合规差距：哪些检查项存在持续问题。"""
        rows = store.rows(self.MODULE)
        item_results: dict[str, list[str]] = {}
        for row in rows:
            item = str(row.get("检查项名称", ""))
            result = str(row.get("合规结果", ""))
            item_results.setdefault(item, []).append(result)

        recurring_failures = []
        for item, results in item_results.items():
            fail_count = sum(1 for r in results if "通" not in r and "pass" not in r.lower())
            if len(results) >= 2 and fail_count >= 1:
                recurring_failures.append({
                    "item": item,
                    "total_checks": len(results),
                    "failures": fail_count,
                    "recurring": fail_count >= 2,
                })

        return {"recurring_failures": sorted(recurring_failures, key=lambda x: x["failures"], reverse=True)}

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["compliance"] = self.compliance_summary()
        base["gaps"] = self.check_gap_analysis()
        return base