/** 代码审查业务领域逻辑：规则操作、AST 摘要、严重度分割。 */

import type { ReviewResult, RuleViolation, FixSuggestion, SeverityLevel } from '@/data/types'

/** 按严重度分割违规列表 */
export function splitBySeverity(violations: RuleViolation[]): Record<SeverityLevel, RuleViolation[]> {
  return {
    "阻断": violations.filter(v => v.severity === "阻断"),
    "严重": violations.filter(v => v.severity === "严重"),
    "警告": violations.filter(v => v.severity === "警告"),
    "建议": violations.filter(v => v.severity === "建议"),
  }
}

/** 计算审查得分：越高越好（满分 100） */
export function reviewScore(result: ReviewResult): number {
  if (result.total_violations === 0) return 100
  const weights: Record<SeverityLevel, number> = {
    "阻断": 25, "严重": 10, "警告": 3, "建议": 1,
  }
  let penalty = 0
  for (const v of result.violations) {
    penalty += weights[v.severity] || 1
  }
  return Math.max(0, Math.round(100 - penalty))
}

/** 提取修复摘要 */
export function extractFixSummary(suggestions: FixSuggestion[]): {
  highPriority: FixSuggestion[]
  normalPriority: FixSuggestion[]
} {
  return {
    highPriority: suggestions.filter(s => s.severity === "阻断" || s.severity === "严重"),
    normalPriority: suggestions.filter(s => s.severity === "警告" || s.severity === "建议"),
  }
}

/** 生成问题分布数据（用于图表） */
export function violationDistribution(violations: RuleViolation[]): {
  labels: string[]
  values: number[]
} {
  const byCategory: Record<string, number> = {}
  for (const v of violations) {
    byCategory[v.rule_id] = (byCategory[v.rule_id] || 0) + 1
  }
  const sorted = Object.entries(byCategory).sort((a, b) => b[1] - a[1])
  return {
    labels: sorted.map(([k]) => k),
    values: sorted.map(([, v]) => v),
  }
}