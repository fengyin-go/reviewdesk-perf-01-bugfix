/** 问题追踪业务领域逻辑：问题状态流转、聚合统计、修复率计算。 */

import type { ActionResult, EntryRow } from '@/data/types'

export type IssueStatus = "草稿" | "待确认" | "已确认" | "已撤回"

/** 问题状态流转规则 */
export const ISSUE_STATUS_FLOW: Record<IssueStatus, IssueStatus[]> = {
  "草稿": ["待确认"],
  "待确认": ["已确认", "已撤回"],
  "已确认": ["已撤回"],
  "已撤回": ["草稿"],
}

/** 获取下一步可执行动作 */
export function nextActions(currentStatus: string): string[] {
  const nextStatuses = ISSUE_STATUS_FLOW[currentStatus as IssueStatus]
  if (!nextStatuses) return []
  return nextStatuses.map(s => {
    const actionMap: Record<string, string> = {
      "待确认": "提交确认",
      "已确认": "确认完成",
      "已撤回": "撤回记录",
      "草稿": "恢复草稿",
    }
    return actionMap[s] || s
  })
}

/** 聚合问题统计 */
export function issueAggregation(items: EntryRow[]): {
  total: number
  byStatus: Record<string, number>
  byType: Record<string, number>
  resolved: number
} {
  const byStatus: Record<string, number> = {}
  const byType: Record<string, number> = {}
  for (const item of items) {
    const status = String(item.status)
    byStatus[status] = (byStatus[status] || 0) + 1
    const type = String(item['问题类型'] || '未知')
    byType[type] = (byType[type] || 0) + 1
  }
  return {
    total: items.length,
    byStatus,
    byType,
    resolved: byStatus['已确认'] || 0,
  }
}