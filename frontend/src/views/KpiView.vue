<template>
  <section class="page" data-module="kpi-dashboard">
    <header class="page-head">
      <div>
        <h2>KPI 指标看板</h2>
        <p class="page-desc">代码审查关键指标：规则覆盖、严重度分布、模块健康度。</p>
      </div>
      <button class="btn primary" @click="handleReload" :disabled="kpiStore.loading.value">
        {{ kpiStore.loading.value ? '加载中...' : '刷新数据' }}
      </button>
    </header>

    <!-- 顶层指标卡片 -->
    <div class="stat-row" v-if="summary">
      <article class="stat-card">
        <span class="stat-label">审查规则总数</span>
        <strong class="stat-value">{{ summary.totalRules }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">业务模块</span>
        <strong class="stat-value">{{ summary.totalModules }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">阻断规则数</span>
        <strong class="stat-value">{{ summary.severityBreakdown['阻断'] || 0 }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">严重规则数</span>
        <strong class="stat-value">{{ summary.severityBreakdown['严重'] || 0 }}</strong>
      </article>
    </div>

    <!-- 严重度分布 -->
    <div class="kpi-section" v-if="summary">
      <h3>严重度规则分布</h3>
      <div class="severity-bar">
        <div v-for="(count, level) in summary.severityBreakdown" :key="level" class="bar-segment">
          <span class="bar-label">{{ level }}</span>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: pct(count, totalRules) + '%', background: severityBarColor(level) }"></div>
          </div>
          <span class="bar-value">{{ count }}</span>
        </div>
      </div>
    </div>

    <!-- 模块健康度 -->
    <div class="kpi-section" v-if="summary">
      <h3>模块健康度</h3>
      <table class="data-table">
        <thead>
          <tr>
            <th>模块</th>
            <th>实体</th>
            <th>总数</th>
            <th>异常数</th>
            <th>草稿</th>
            <th>待确认</th>
            <th>已确认</th>
            <th>健康度</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in summary.moduleReport" :key="item.name">
            <td>{{ item.name }}</td>
            <td>{{ item.entity }}</td>
            <td>{{ item.total }}</td>
            <td :class="{ 'text-danger': item.abnormal > 0 }">{{ item.abnormal }}</td>
            <td>{{ item.statusBreakdown['草稿'] || 0 }}</td>
            <td>{{ item.statusBreakdown['待确认'] || 0 }}</td>
            <td>{{ item.statusBreakdown['已确认'] || 0 }}</td>
            <td>
              <span class="health-badge" :class="healthClass(item)">{{ item.total }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="error-text" v-if="kpiStore.error.value">{{ kpiStore.error.value }}</p>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useKpi } from '@/composables/useKpi'

const kpiStore = useKpi()
const summary = computed(() => kpiStore.summary())
const totalRules = computed(() => summary.value?.totalRules || 1)

function pct(count: number, total: number): number {
  return Math.round((count / Math.max(total, 1)) * 100)
}

function severityBarColor(level: string): string {
  const colors: Record<string, string> = {
    '阻断': '#e74c3c', '严重': '#e67e22', '警告': '#f1c40f', '建议': '#3498db',
  }
  return colors[level] || '#95a5a6'
}

function healthClass(item: { total: number; abnormal: number }): string {
  if (item.total === 0) return 'healthy'
  const ratio = item.abnormal / item.total
  if (ratio > 0.3) return 'danger'
  if (ratio > 0.1) return 'warning'
  return 'healthy'
}

function handleReload() { kpiStore.load() }

onMounted(() => { kpiStore.load() })
</script>

<style scoped>
.kpi-section { margin-top: 24px; background: var(--panel-bg, #fff); border-radius: 8px; padding: 20px; border: 1px solid var(--border-color, #e0e0e0); }
.kpi-section h3 { margin: 0 0 16px; }
.severity-bar { display: flex; flex-direction: column; gap: 12px; }
.bar-segment { display: flex; align-items: center; gap: 12px; }
.bar-label { width: 60px; font-size: 13px; font-weight: 600; text-align: right; }
.bar-track { flex: 1; height: 24px; background: #f0f0f0; border-radius: 4px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; transition: width 0.3s; }
.bar-value { width: 40px; font-size: 14px; font-weight: 700; text-align: center; }
.health-badge { padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }
.healthy { background: #d4edda; color: #155724; }
.warning { background: #fff3cd; color: #856404; }
.danger { background: #f8d7da; color: #721c24; }
.text-danger { color: #e74c3c; }
</style>