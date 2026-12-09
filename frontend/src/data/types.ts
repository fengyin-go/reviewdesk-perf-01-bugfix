/** 工作台与 AI 审查的数据类型定义。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

// AI 审查类型
export type SeverityLevel = "阻断" | "严重" | "警告" | "建议"

export type RuleViolation = {
  rule_id: string
  rule_name: string
  severity: SeverityLevel
  line: number
  code_snippet: string
  message: string
}

export type FixSuggestion = {
  rule_id: string
  rule_name: string
  severity: string
  file_path: string
  line: number
  code_snippet: string
  issue: string
  fix_suggestion: string
  estimated_impact: string
  category: string
}

export type ReviewResult = {
  review_no: string
  rule_version: string
  accepted_at: string
  file_path: string
  language: string
  total_violations: number
  by_severity: Record<string, number>
  violations: RuleViolation[]
  fix_suggestions: FixSuggestion[]
}

export type BatchReviewResult = {
  total_files: number
  total_violations: number
  file_summaries: { file_path: string; violations: number; lines: number }[]
}

export type SimilarityResult = {
  total_segments: number
  similar_pairs: number
  results: {
    source_file: string
    target_file: string
    similarity_score: number
    hamming_distance: number
    source_lines: number
    target_lines: number
    overlap_estimate: string
  }[]
}

export type CompatResult = {
  compatible: boolean
  norm_version: string
  code_version: string
  issues: { type: string; message: string; severity: string; rule_id?: string }[]
  warnings: { type: string; message: string; severity: string }[]
  deprecated_rules: string[]
  new_rules_count: number
}

export type KpiMetrics = {
  code_review_metrics: {
    total_rules: number
    severity_levels: Record<string, number>
  }
}

export type ModuleSnapshot = {
  module: string
  entity: string
  artifact: string
  count: number
  by_status: Record<string, number>
  abnormal: number
}

export type KpiDashboardResult = {
  metrics: KpiMetrics
  module_snapshots: Record<string, ModuleSnapshot>
  total_modules: number
}