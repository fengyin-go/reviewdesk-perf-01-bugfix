import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult, EntryRow, OverviewResult, PageResult,
  ReviewResult, BatchReviewResult, SimilarityResult,
  CompatResult, KpiDashboardResult,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// AI 代码审查 API
export async function runCodeReview(
  code: string,
  filePath: string = 'review.py',
  language: string = 'python',
  ruleIds?: string[],
): Promise<ReviewResult> {
  const response = await request('/api/review/run', {
    method: 'POST',
    body: JSON.stringify({ code, file_path: filePath, language, rule_ids: ruleIds || null }),
  })
  if (!response.ok) throw new Error('代码审查执行失败')
  return await response.json()
}

export async function batchCodeReview(
  files: { file_path: string; code: string }[],
  language: string = 'python',
): Promise<BatchReviewResult> {
  const response = await request('/api/review/batch', {
    method: 'POST',
    body: JSON.stringify({ files, language }),
  })
  if (!response.ok) throw new Error('批量审查执行失败')
  return await response.json()
}

export async function checkSimilarity(
  segments: { file_name: string; content: string }[],
): Promise<SimilarityResult> {
  const response = await request('/api/review/similarity', {
    method: 'POST',
    body: JSON.stringify({ segments }),
  })
  if (!response.ok) throw new Error('相似度检测失败')
  return await response.json()
}

export async function checkCompatibility(params: {
  repo: string
  branch?: string
  python_version?: string
  norm_version_id: string
  norm_version_number?: string
  norm_effective_date?: string
  norm_min_python?: string
  norm_max_python?: string
  deprecated_rules?: string[]
  new_rules?: string[]
}): Promise<CompatResult> {
  const response = await request('/api/review/compat', {
    method: 'POST',
    body: JSON.stringify({
      repo: params.repo,
      branch: params.branch || 'main',
      python_version: params.python_version || '3.11',
      norm_version_id: params.norm_version_id,
      norm_version_number: params.norm_version_number || '1.0.0',
      norm_effective_date: params.norm_effective_date || '2026-01-01',
      norm_min_python: params.norm_min_python || null,
      norm_max_python: params.norm_max_python || null,
      deprecated_rules: params.deprecated_rules || [],
      new_rules: params.new_rules || [],
    }),
  })
  if (!response.ok) throw new Error('兼容性检查失败')
  return await response.json()
}

export async function loadKpiDashboard(): Promise<KpiDashboardResult> {
  const response = await request('/api/kpi/dashboard')
  if (!response.ok) throw new Error('KPI 看板数据读取失败')
  return await response.json()
}

export async function listReviewRules(language?: string): Promise<{
  total: number
  rules: { rule_id: string; name: string; category: string; severity: string; description: string; applicable_languages: string[] }[]
}> {
  const params = language ? `?language=${language}` : ''
  const response = await request(`/api/review/rules${params}`)
  if (!response.ok) throw new Error('审查规则列表读取失败')
  return await response.json()
}