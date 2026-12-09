"""AI 代码审查 API：代码提交审查、规则匹配、相似度检测、兼容性检查、修复建议、KPI 看板。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.code_review_engine import (
    BUILTIN_RULES,
    CodeVersion,
    NormVersion,
    ReviewSession,
    check_norm_compat,
    compute_review_stats,
    detect_similar_segments,
    generate_fix_suggestions,
    match_rules,
)
from app.store import store

review_router = APIRouter(prefix="/api/review", tags=["AI 代码审查"])


class ReviewRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=100000, description="待审查的源码内容")
    file_path: str = Field(default="unknown.py", description="代码文件路径")
    language: str = Field(default="python", description="编程语言")
    rule_ids: list[str] | None = Field(default=None, description="指定审查规则 ID，为 None 则使用全部内置规则")
    norm_version_id: str | None = Field(default=None, description="规范版本 ID")
    code_version: str | None = Field(default=None, description="代码语言版本（如 Python 3.11）")


class BatchReviewRequest(BaseModel):
    files: list[dict[str, str]] = Field(..., min_length=1, max_length=50, description="批量审查的文件列表，每项为 {file_path, code}")
    language: str = Field(default="python")
    rule_ids: list[str] | None = None


class SimilarityRequest(BaseModel):
    segments: list[dict[str, str]] = Field(..., min_length=2, max_length=50, description="代码片段列表，每项为 {file_name, content}")


class CompatRequest(BaseModel):
    repo: str = Field(..., description="代码仓库")
    branch: str = Field(default="main")
    python_version: str = Field(default="3.11", description="代码使用的 Python 版本")
    norm_version_id: str = Field(..., description="规范版本 ID")
    norm_version_number: str = Field(default="1.0.0")
    norm_effective_date: str = Field(default="2026-01-01")
    norm_min_python: str | None = Field(default=None)
    norm_max_python: str | None = Field(default=None)
    deprecated_rules: list[str] = Field(default_factory=list)
    new_rules: list[str] = Field(default_factory=list)


class ReviewStatsRequest(BaseModel):
    sessions: list[dict] = Field(..., min_length=1, description="审查会话列表")


@review_router.post("/run")
def run_review(req: ReviewRequest):
    """对代码片段执行 AI 审查。

    受理时快照当前生效的规则版本并持久化回执，审查编号可用于审查记录登记。
    审查结果永远归属本次提交的文件与受理时实际使用的规则版本。

    Returns:
        review_no, rule_version, rules_matched, violations, fix_suggestions
    """
    rules = None
    if req.rule_ids:
        rules = [r for r in BUILTIN_RULES if r.rule_id in req.rule_ids]
        if not rules:
            raise HTTPException(422, f"未找到指定规则：{req.rule_ids}")

    # 受理瞬间绑定当前生效的规则版本：发布新版后受理的审查用新版，
    # 此前已受理的审查仍归属它实际使用的旧版。
    rule_version = store.current_rule_version()

    results = match_rules(req.code, req.file_path, rules, req.language)
    suggestions = generate_fix_suggestions(results, req.code, req.file_path)

    by_severity = {}
    for r in results:
        sev = r.severity.value
        by_severity[sev] = by_severity.get(sev, 0) + 1

    violations = [
        {
            "rule_id": r.rule.rule_id,
            "rule_name": r.rule.name,
            "severity": r.severity.value,
            "line": r.line,
            "code_snippet": r.code_snippet,
            "message": r.message,
        }
        for r in results
    ]

    review_no = store.save_intake({
        "file_path": req.file_path,
        "language": req.language,
        "code": req.code,
        "rule_version": rule_version,
        "total_violations": len(results),
        "by_severity": by_severity,
        "violations": violations,
        "fix_suggestions": suggestions,
    })
    intake = store.get_intake(review_no) or {}

    return {
        "review_no": review_no,
        "rule_version": rule_version,
        "accepted_at": intake.get("accepted_at", ""),
        "file_path": req.file_path,
        "language": req.language,
        "total_violations": len(results),
        "by_severity": by_severity,
        "violations": violations,
        "fix_suggestions": suggestions,
    }


@review_router.get("/intakes")
def list_intakes():
    """列出全部已受理审查的回执摘要（含登记状态），供审查记录工作台回查。"""
    registered = {
        str(row.get("审查编号", "")).strip()
        for row in store.rows("cr_review_log")
    }
    items = []
    for intake in store.list_intakes():
        items.append({
            "review_no": intake["review_no"],
            "file_path": intake.get("file_path", ""),
            "language": intake.get("language", ""),
            "rule_version": intake.get("rule_version", ""),
            "total_violations": intake.get("total_violations", 0),
            "accepted_at": intake.get("accepted_at", ""),
            "registered": intake["review_no"] in registered,
        })
    return {"total": len(items), "items": items}


@review_router.get("/intake/{review_no}")
def get_intake(review_no: str):
    """凭审查编号查询受理回执：违规明细、原文件与实际使用的规则版本。"""
    intake = store.get_intake(review_no)
    if intake is None:
        raise HTTPException(404, f"审查编号 {review_no} 未受理或不存在")
    registered = any(
        str(row.get("审查编号", "")).strip() == review_no
        for row in store.rows("cr_review_log")
    )
    return {**intake, "registered": registered}


@review_router.post("/batch")
def batch_review(req: BatchReviewRequest):
    """批量审查多个文件。"""
    all_violations = []
    file_summaries = []

    for file_info in req.files:
        code = file_info.get("code", "")
        path = file_info.get("file_path", "unknown.py")
        results = match_rules(code, path, None, req.language)
        all_violations.extend(results)
        file_summaries.append({
            "file_path": path,
            "violations": len(results),
            "lines": len(code.splitlines()),
        })

    return {
        "total_files": len(req.files),
        "total_violations": len(all_violations),
        "file_summaries": file_summaries,
    }


@review_router.post("/similarity")
def check_similarity(req: SimilarityRequest):
    """检测代码片段间的相似度（SimHash）。"""
    segments = [(s["file_name"], s["content"]) for s in req.segments]
    results = detect_similar_segments(segments)
    return {
        "total_segments": len(req.segments),
        "similar_pairs": len(results),
        "results": results,
    }


@review_router.post("/compat")
def check_compatibility(req: CompatRequest):
    """检查代码版本与规范版本的兼容性。"""
    code_ver = CodeVersion(
        repo=req.repo,
        branch=req.branch,
        python_version=req.python_version,
        norm_version_applied=req.norm_version_id,
    )
    norm_ver = NormVersion(
        version_id=req.norm_version_id,
        version_number=req.norm_version_number,
        effective_date=req.norm_effective_date,
        changes=[],
        min_python_version=req.norm_min_python,
        max_python_version=req.norm_max_python,
        deprecated_rules=req.deprecated_rules,
        new_rules=req.new_rules,
    )
    result = check_norm_compat(code_ver, norm_ver)
    return result


@review_router.post("/stats")
def compute_stats(req: ReviewStatsRequest):
    """计算审查统计数据（KPI 看板数据源）。"""
    sessions = []
    for s in req.sessions:
        from app.code_review_engine import MatchResult
        match_results = []
        for v in s.get("violations", []):
            rule = next((r for r in BUILTIN_RULES if r.rule_id == v.get("rule_id")), BUILTIN_RULES[0])
            m = MatchResult(
                rule=rule,
                severity=rule.severity_preset,
                file_path=s.get("file_path", ""),
                line=v.get("line", 0),
                code_snippet=v.get("snippet", ""),
                message=v.get("message", ""),
            )
            match_results.append(m)
        sessions.append(ReviewSession(
            session_id=s.get("session_id", ""),
            file_path=s.get("file_path", ""),
            review_date=s.get("date", ""),
            total_lines=s.get("total_lines", 0),
            match_results=match_results,
            duration_ms=s.get("duration_ms", 0),
        ))
    stats = compute_review_stats(sessions)
    return stats


@review_router.get("/rules")
def list_review_rules(language: str | None = Query(default=None)):
    """列出所有可用的审查规则。"""
    rules = BUILTIN_RULES
    if language:
        rules = [r for r in rules if language in r.applicable_languages]
    return {
        "total": len(rules),
        "rules": [
            {
                "rule_id": r.rule_id,
                "name": r.name,
                "category": r.category,
                "severity": r.severity_preset.value,
                "description": r.description,
                "applicable_languages": r.applicable_languages,
            }
            for r in rules
        ],
    }


kpi_router = APIRouter(prefix="/api/kpi", tags=["KPI 指标看板"])


@kpi_router.get("/dashboard")
def kpi_dashboard():
    """获取 KPI 看板大数据。"""
    from app.services import SERVICE_CLASSES
    metrics = {
        "code_review_metrics": {
            "total_rules": len(BUILTIN_RULES),
            "severity_levels": {"阻断": 0, "严重": 0, "警告": 0, "建议": 0},
        },
    }
    for rule in BUILTIN_RULES:
        sev = rule.severity_preset.value
        if sev in metrics["code_review_metrics"]["severity_levels"]:
            metrics["code_review_metrics"]["severity_levels"][sev] += 1

    module_stats = {}
    for name, svc_cls in SERVICE_CLASSES.items():
        svc = svc_cls()
        module_stats[name] = svc.domain_snapshot()

    return {
        "metrics": metrics,
        "module_snapshots": module_stats,
        "total_modules": len(SERVICE_CLASSES),
    }