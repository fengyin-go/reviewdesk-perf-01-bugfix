<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">AI 代码规范审查台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">AI 自动检测代码规范问题并标注严重度，支持审查批次管理与修复建议追踪。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "AI 代码审查", path: "/ai-review" }, { label: "KPI 看板", path: "/kpi-dashboard" }, { label: "代码登记", path: "/code_entry" }, { label: "规范字典", path: "/norm_dict" }, { label: "审查规则", path: "/review_rule" }, { label: "问题标注", path: "/issue_mark" }, { label: "审查记录", path: "/cr_review_log" }, { label: "审查批次", path: "/review_batch2" }, { label: "修复建议", path: "/fix_suggest" }, { label: "严重度分级", path: "/severity" }, { label: "规范版本", path: "/norm_ver" }, { label: "合规检查", path: "/compliance2" }, { label: "审查统计", path: "/review_stat" }, { label: "代码比对", path: "/diff_compare" }, { label: "归档管理", path: "/archive2" }, { label: "通知模板", path: "/notify_tmpl2" }, { label: "访问控制", path: "/priv_cfg" }, { label: "操作日志", path: "/cr_audit_log" }, { label: "规则发布", path: "/rule_publish" }, { label: "指标看板", path: "/kpi_dash" }]
</script>
