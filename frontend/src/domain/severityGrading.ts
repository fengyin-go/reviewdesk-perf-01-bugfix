/** 严重度分级业务领域逻辑：等级判定、SLA 时效、严重度矩阵。 */

export type SeverityLevel = "阻断" | "严重" | "警告" | "建议"

export const SEVERITY_COLORS: Record<SeverityLevel, string> = {
  "阻断": "#e74c3c",
  "严重": "#e67e22",
  "警告": "#f1c40f",
  "建议": "#3498db",
}

export const SEVERITY_SLA: Record<SeverityLevel, number> = {
  "阻断": 4,
  "严重": 24,
  "警告": 72,
  "建议": 168,
}

/** 获取严重度对应的 CSS 类名 */
export function severityClass(level: SeverityLevel): string {
  const map: Record<SeverityLevel, string> = {
    "阻断": "severity-blocker",
    "严重": "severity-critical",
    "警告": "severity-warning",
    "建议": "severity-suggestion",
  }
  return map[level] || ""
}

/** 获取 SLA 描述 */
export function slaDescription(level: SeverityLevel): string {
  const hours = SEVERITY_SLA[level]
  if (hours < 24) return `${hours} 小时内`
  if (hours < 72) return `${hours / 24} 天内`
  return `${Math.round(hours / 24)} 天内`
}

/** 严重度排序权重 */
export function severityWeight(level: SeverityLevel): number {
  const weights: Record<SeverityLevel, number> = {
    "阻断": 0, "严重": 1, "警告": 2, "建议": 3,
  }
  return weights[level] || 99
}