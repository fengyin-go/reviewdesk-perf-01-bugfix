"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.code_entry import CodeEntryService
from app.services.norm_dict import NormDictService
from app.services.review_rule import ReviewRuleService
from app.services.issue_mark import IssueMarkService
from app.services.cr_review_log import CrReviewLogService
from app.services.review_batch2 import ReviewBatch2Service
from app.services.fix_suggest import FixSuggestService
from app.services.severity import SeverityService
from app.services.norm_ver import NormVerService
from app.services.compliance2 import Compliance2Service
from app.services.review_stat import ReviewStatService
from app.services.diff_compare import DiffCompareService
from app.services.archive2 import Archive2Service
from app.services.notify_tmpl2 import NotifyTmpl2Service
from app.services.priv_cfg import PrivCfgService
from app.services.cr_audit_log import CrAuditLogService
from app.services.rule_publish import RulePublishService
from app.services.kpi_dash import KpiDashService

SERVICES: dict[str, BaseModuleService] = {
    "code_entry": CodeEntryService(),
    "norm_dict": NormDictService(),
    "review_rule": ReviewRuleService(),
    "issue_mark": IssueMarkService(),
    "cr_review_log": CrReviewLogService(),
    "review_batch2": ReviewBatch2Service(),
    "fix_suggest": FixSuggestService(),
    "severity": SeverityService(),
    "norm_ver": NormVerService(),
    "compliance2": Compliance2Service(),
    "review_stat": ReviewStatService(),
    "diff_compare": DiffCompareService(),
    "archive2": Archive2Service(),
    "notify_tmpl2": NotifyTmpl2Service(),
    "priv_cfg": PrivCfgService(),
    "cr_audit_log": CrAuditLogService(),
    "rule_publish": RulePublishService(),
    "kpi_dash": KpiDashService(),
}

SERVICE_CLASSES: dict[str, type] = {
    "code_entry": CodeEntryService,
    "norm_dict": NormDictService,
    "review_rule": ReviewRuleService,
    "issue_mark": IssueMarkService,
    "cr_review_log": CrReviewLogService,
    "review_batch2": ReviewBatch2Service,
    "fix_suggest": FixSuggestService,
    "severity": SeverityService,
    "norm_ver": NormVerService,
    "compliance2": Compliance2Service,
    "review_stat": ReviewStatService,
    "diff_compare": DiffCompareService,
    "archive2": Archive2Service,
    "notify_tmpl2": NotifyTmpl2Service,
    "priv_cfg": PrivCfgService,
    "cr_audit_log": CrAuditLogService,
    "rule_publish": RulePublishService,
    "kpi_dash": KpiDashService,
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
