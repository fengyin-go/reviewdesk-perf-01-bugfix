"""代码比对领域服务：SimHash 相似度比较、差异片段提取、代码重复检测。

核心职责：
- 对代码片段执行 SimHash 相似度计算和汉明距离比较
- 管理代码比对记录（原代码号、新代码号、差异摘要）
- 检测代码库中的相似/重复代码段
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store
from app.code_review_engine import compute_simhash, simhash_distance


class DiffCompareService(BaseModuleService):
    MODULE = "diff_compare"
    ENTITY = "代码比对"
    OPERATION_TERM = "生成比对"

    LIST_FIELDS = ["原代码号", "新代码号", "差异摘要", "登记编号", "负责人", "生效版本", "附注"]
    REQUIRED_FIELDS = ["原代码号", "新代码号", "差异摘要"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"生成比对": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    ACTION_HOLD = None

    def compute_diff(self, original: str, modified: str, label_a: str = "原版本", label_b: str = "新版本") -> dict[str, Any]:
        """计算两个代码片段的 SimHash 相似度和差异信息。

        返回相似度评分、汉明距离和是否高度相似。
        """
        hash_a = compute_simhash(original)
        hash_b = compute_simhash(modified)
        distance = simhash_distance(hash_a, hash_b)
        similarity = round(1.0 - (distance / 64.0), 4)

        original_lines = original.splitlines()
        modified_lines = modified.splitlines()

        return {
            "original_hash": hex(hash_a),
            "modified_hash": hex(hash_b),
            "hamming_distance": distance,
            "similarity_score": similarity,
            "is_highly_similar": similarity >= 0.85,
            "original_lines": len(original_lines),
            "modified_lines": len(modified_lines),
            "line_diff": len(modified_lines) - len(original_lines),
            "label": {label_a: len(original_lines), label_b: len(modified_lines)},
        }

    def batch_similarity(self, code_batch: list[dict[str, str]]) -> list[dict[str, Any]]:
        """批量检测代码片段间的相似度。

        code_batch: [{"code_id": "...", "content": "..."}, ...]
        返回所有相似对列表。
        """
        hashes = [
            (item["code_id"], item["content"], compute_simhash(item["content"]))
            for item in code_batch
        ]
        results = []
        for i in range(len(hashes)):
            for j in range(i + 1, len(hashes)):
                dist = simhash_distance(hashes[i][2], hashes[j][2])
                sim = round(1.0 - (dist / 64.0), 4)
                if sim >= 0.80:
                    results.append({
                        "source_id": hashes[i][0],
                        "target_id": hashes[j][0],
                        "similarity": sim,
                        "hamming_distance": dist,
                    })
        return sorted(results, key=lambda x: x["similarity"], reverse=True)

    def overview_diff_summary(self) -> dict[str, Any]:
        """汇总所有比对记录的概览。"""
        rows = store.rows(self.MODULE)
        similar_count = 0
        total = len(rows)
        for row in rows:
            desc = str(row.get("差异摘要", ""))
            if "高度相似" in desc or "similar" in desc.lower():
                similar_count += 1
        return {
            "total_comparisons": total,
            "similar_pairs_found": similar_count,
            "similarity_rate": round(similar_count / max(total, 1) * 100, 1),
        }

    def domain_snapshot(self) -> dict[str, Any]:
        base = super().domain_snapshot()
        base["overview"] = self.overview_diff_summary()
        return base