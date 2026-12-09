import { ref } from 'vue'
import { runCodeReview, batchCodeReview, checkSimilarity, checkCompatibility, listReviewRules } from '@/api/backend-service'
import type { ReviewResult, BatchReviewResult, SimilarityResult, CompatResult } from '@/data/types'
import { reviewScore, splitBySeverity } from '@/domain/codeReview'

export function useCodeReview() {
  const loading = ref(false)
  const error = ref('')
  const result = ref<ReviewResult | null>(null)
  const batchResult = ref<BatchReviewResult | null>(null)
  const similarityResult = ref<SimilarityResult | null>(null)
  const compatResult = ref<CompatResult | null>(null)
  const rules = ref<{ rule_id: string; name: string; category: string; severity: string; description: string }[]>([])

  // 单调递增的请求序号：只有最新一次提交的响应允许写回页面，
  // 清空或再次提交都会使在途的旧响应失效，防止旧结果错位覆盖。
  let requestSeq = 0

  async function review(code: string, filePath?: string, language?: string) {
    const seq = ++requestSeq
    loading.value = true
    error.value = ''
    try {
      const data = await runCodeReview(code, filePath, language)
      if (seq !== requestSeq) return // 旧响应迟到：页面已属于新的编辑内容，丢弃
      result.value = data
    } catch (e) {
      if (seq !== requestSeq) return
      error.value = e instanceof Error ? e.message : '审查执行失败'
    } finally {
      if (seq === requestSeq) loading.value = false
    }
  }

  function clear() {
    // 使在途请求失效并立即释放按钮，不必等旧请求返回。
    requestSeq++
    loading.value = false
    error.value = ''
    result.value = null
  }

  async function batchReview(files: { file_path: string; code: string }[], language?: string) {
    loading.value = true
    error.value = ''
    try {
      batchResult.value = await batchCodeReview(files, language)
    } catch (e) {
      error.value = e instanceof Error ? e.message : '批量审查失败'
    } finally {
      loading.value = false
    }
  }

  async function reviewSimilarity(segments: { file_name: string; content: string }[]) {
    loading.value = true
    error.value = ''
    try {
      similarityResult.value = await checkSimilarity(segments)
    } catch (e) {
      error.value = e instanceof Error ? e.message : '相似度检测失败'
    } finally {
      loading.value = false
    }
  }

  async function reviewCompat(params: Parameters<typeof checkCompatibility>[0]) {
    loading.value = true
    error.value = ''
    try {
      compatResult.value = await checkCompatibility(params)
    } catch (e) {
      error.value = e instanceof Error ? e.message : '兼容性检查失败'
    } finally {
      loading.value = false
    }
  }

  async function loadRules(language?: string) {
    try {
      const data = await listReviewRules(language)
      rules.value = data.rules
    } catch {
      // rules already empty
    }
  }

  const score = () => reviewScore(result.value!)

  const grouped = () => result.value ? splitBySeverity(result.value.violations) : null

  return {
    loading, error, result, batchResult, similarityResult, compatResult, rules,
    review, batchReview, reviewSimilarity, reviewCompat, loadRules, clear,
    score, grouped,
  }
}