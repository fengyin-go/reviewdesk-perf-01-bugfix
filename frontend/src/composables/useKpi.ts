import { ref } from 'vue'
import { loadKpiDashboard } from '@/api/backend-service'
import type { KpiDashboardResult } from '@/data/types'
import { extractKpiSummary } from '@/domain/kpiAnalysis'

export function useKpi() {
  const loading = ref(false)
  const error = ref('')
  const data = ref<KpiDashboardResult | null>(null)

  async function load() {
    loading.value = true
    error.value = ''
    try {
      data.value = await loadKpiDashboard()
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'KPI 数据加载失败'
    } finally {
      loading.value = false
    }
  }

  const summary = () => data.value ? extractKpiSummary(data.value) : null

  return { loading, error, data, load, summary }
}