/** KPI 看板分析领域逻辑：指标计算、趋势判断、聚合视图。 */

import type { KpiDashboardResult, ModuleSnapshot } from '@/data/types'

/** 从 KPI 看板数据中提取关键指标 */
export function extractKpiSummary(data: KpiDashboardResult): {
  totalRules: number
  totalModules: number
  severityBreakdown: Record<string, number>
  moduleReport: {
    name: string
    entity: string
    total: number
    abnormal: number
    statusBreakdown: Record<string, number>
  }[]
} {
  return {
    totalRules: data.metrics.code_review_metrics.total_rules,
    totalModules: data.total_modules,
    severityBreakdown: data.metrics.code_review_metrics.severity_levels,
    moduleReport: Object.entries(data.module_snapshots).map(([key, snap]) => ({
      name: key,
      entity: snap.entity,
      total: snap.count,
      abnormal: snap.abnormal,
      statusBreakdown: snap.by_status,
    })),
  }
}

/** 判断状态趋势：上升/下降/稳定 */
export function trendDirection(current: number, previous: number): 'up' | 'down' | 'stable' {
  if (current > previous) return 'up'
  if (current < previous) return 'down'
  return 'stable'
}

/** 计算模块健康度 */
export function moduleHealth(snapshot: ModuleSnapshot): number {
  if (snapshot.count === 0) return 100
  const abnormalRatio = snapshot.abnormal / snapshot.count
  const pendingRatio = (snapshot.by_status['待确认'] || 0) / snapshot.count
  const score = Math.max(0, Math.round(100 - abnormalRatio * 50 - pendingRatio * 30))
  return score
}