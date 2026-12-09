<template>
  <section class="page" data-module="ai-review">
    <header class="page-head">
      <div>
        <h2>AI 代码审查台</h2>
        <p class="page-desc">提交代码片段，AI 自动检测规则违规、判定严重度并生成修复建议。</p>
      </div>
    </header>

    <div class="review-layout">
      <!-- 代码输入区 -->
      <div class="review-panel">
        <label class="review-label">
          <span>文件路径</span>
          <input v-model="filePath" placeholder="src/services/payment.py" class="review-input" />
        </label>
        <label class="review-label">
          <span>编程语言</span>
          <select v-model="language" class="review-input">
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
            <option value="typescript">TypeScript</option>
            <option value="go">Go</option>
          </select>
        </label>
        <label class="review-label">
          <span>代码内容</span>
          <textarea
            v-model="codeInput"
            class="review-textarea"
            rows="18"
            placeholder="# 请输入待审查的代码...&#10;def get_order(order_id):&#10;    sql = f'SELECT * FROM orders WHERE id={order_id}'&#10;    result = db.execute(sql)&#10;    return result"
          ></textarea>
        </label>
        <div class="review-actions">
          <button class="btn primary" data-testid="run-review" :disabled="reviewStore.loading.value" @click="handleReview">
            {{ reviewStore.loading.value ? '审查中...' : '执行代码审查' }}
          </button>
          <button class="btn ghost" @click="handleClear">清空</button>
        </div>
      </div>

      <!-- 审查结果区 -->
      <div class="result-panel" v-if="reviewStore.result.value">
        <div class="result-header">
          <h3>审查结果</h3>
          <div class="result-summary">
            <span class="summary-badge" :class="'badge-' + (reviewStore.score() >= 80 ? 'good' : reviewStore.score() >= 50 ? 'warn' : 'bad')">
              得分：{{ reviewStore.score() }}
            </span>
            <span class="summary-text">共发现 {{ reviewStore.result.value.total_violations }} 个问题</span>
          </div>
        </div>

        <!-- 受理回执：结果归属的审查编号、文件与实际使用的规则版本 -->
        <div class="result-receipt" data-testid="review-receipt">
          <span>审查编号：<strong data-testid="receipt-no">{{ reviewStore.result.value.review_no }}</strong></span>
          <span>文件：<code>{{ reviewStore.result.value.file_path }}</code></span>
          <span>规则版本：<strong data-testid="receipt-version">{{ reviewStore.result.value.rule_version }}</strong></span>
        </div>

        <!-- 严重度统计 -->
        <div class="severity-stats" v-if="reviewStore.grouped()">
          <div v-for="(items, severity) in reviewStore.grouped()" :key="severity" class="severity-stat" v-show="items.length">
            <span class="severity-dot" :style="{ background: severityColors[severity as keyof typeof severityColors] }"></span>
            <strong>{{ severity }}</strong>：{{ items.length }} 项
          </div>
        </div>

        <!-- 违规列表 -->
        <div class="violation-list" v-if="reviewStore.result.value.violations.length">
          <article v-for="(v, i) in reviewStore.result.value.violations" :key="i" class="violation-item">
            <div class="violation-head">
              <span class="severity-badge" :style="{ background: severityColors[v.severity as keyof typeof severityColors] }">{{ v.severity }}</span>
              <strong>{{ v.rule_name }}</strong>
              <code>{{ v.rule_id }}</code>
              <span class="violation-line">第 {{ v.line }} 行</span>
            </div>
            <p class="violation-msg">{{ v.message }}</p>
            <pre class="violation-code" v-if="v.code_snippet"><code>{{ v.code_snippet }}</code></pre>
          </article>
        </div>

        <!-- 修复建议 -->
        <div class="fix-section" v-if="reviewStore.result.value.fix_suggestions.length">
          <h4>修复建议</h4>
          <article v-for="(s, i) in reviewStore.result.value.fix_suggestions" :key="i" class="fix-item">
            <div class="fix-head">
              <span class="severity-badge" :style="{ background: severityColors[s.severity as keyof typeof severityColors] }">{{ s.severity }}</span>
              <strong>{{ s.rule_name }}</strong>
              <span class="fix-line">第 {{ s.line }} 行</span>
            </div>
            <p class="fix-suggest">{{ s.fix_suggestion }}</p>
            <span class="fix-impact">{{ s.estimated_impact }}</span>
          </article>
        </div>
      </div>

      <!-- 空状态 -->
      <div class="empty-panel" v-if="!reviewStore.result.value && !reviewStore.loading.value">
        <p class="empty-text">提交代码后，AI 审查引擎将自动分析并报告结果。</p>
      </div>
    </div>

    <p class="error-text" v-if="reviewStore.error.value">{{ reviewStore.error.value }}</p>
  </section>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useCodeReview } from '@/composables/useCodeReview'
import { SEVERITY_COLORS } from '@/domain/severityGrading'

const reviewStore = useCodeReview()
const severityColors = SEVERITY_COLORS

const codeInput = ref('')
const filePath = ref('review.py')
const language = ref('python')

async function handleReview() {
  if (!codeInput.value.trim()) return
  await reviewStore.review(codeInput.value, filePath.value, language.value)
}

function handleClear() {
  codeInput.value = ''
  reviewStore.clear()
}

onMounted(() => { reviewStore.loadRules(language.value) })
</script>

<style scoped>
.review-layout { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-top: 16px; }
.review-panel { background: var(--panel-bg, #fff); border-radius: 8px; padding: 20px; border: 1px solid var(--border-color, #e0e0e0); }
.review-label { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
.review-label span { font-weight: 600; font-size: 13px; color: var(--text-secondary); }
.review-input { padding: 8px 12px; border: 1px solid var(--border-color, #ccc); border-radius: 6px; font-size: 14px; }
.review-textarea { padding: 12px; border: 1px solid var(--border-color, #ccc); border-radius: 6px; font-family: 'Fira Code', monospace; font-size: 13px; line-height: 1.5; resize: vertical; }
.review-actions { display: flex; gap: 8px; margin-top: 12px; }
.result-panel { background: var(--panel-bg, #fff); border-radius: 8px; padding: 20px; border: 1px solid var(--border-color, #e0e0e0); overflow-y: auto; max-height: 80vh; }
.result-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.result-header h3 { margin: 0; }
.result-receipt { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; color: var(--text-secondary); background: #f0f4f8; border: 1px solid var(--border-color, #e0e0e0); border-radius: 6px; padding: 8px 12px; margin-bottom: 16px; }
.summary-badge { padding: 4px 12px; border-radius: 20px; font-weight: 700; font-size: 13px; color: #fff; }
.badge-good { background: #27ae60; }
.badge-warn { background: #e67e22; }
.badge-bad { background: #e74c3c; }
.summary-text { font-size: 14px; color: var(--text-secondary); }
.severity-stats { display: flex; gap: 16px; margin-bottom: 16px; flex-wrap: wrap; }
.severity-stat { display: flex; align-items: center; gap: 4px; font-size: 14px; }
.severity-dot { width: 10px; height: 10px; border-radius: 50%; }
.violation-list { display: flex; flex-direction: column; gap: 12px; }
.violation-item { padding: 12px; border: 1px solid var(--border-color, #eee); border-radius: 6px; background: #fafafa; }
.violation-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.severity-badge { padding: 2px 8px; border-radius: 4px; color: #fff; font-size: 11px; font-weight: 600; }
.violation-line, .fix-line { font-size: 12px; color: var(--text-muted); }
.violation-msg { margin: 6px 0; font-size: 14px; }
.violation-code { background: #f5f5f5; padding: 8px; border-radius: 4px; font-size: 12px; margin: 6px 0 0; overflow-x: auto; }
.fix-section { margin-top: 16px; }
.fix-section h4 { margin: 0 0 12px; }
.fix-item { padding: 10px; border: 1px dashed var(--border-color); border-radius: 6px; margin-bottom: 8px; }
.fix-head { display: flex; align-items: center; gap: 8px; }
.fix-suggest { margin: 6px 0; font-size: 14px; color: #2c3e50; }
.fix-impact { font-size: 12px; color: var(--text-muted); }
.empty-panel { display: flex; align-items: center; justify-content: center; grid-column: 2; }
.empty-text { font-size: 16px; color: var(--text-muted); text-align: center; }
</style>