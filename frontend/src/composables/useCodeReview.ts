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

  async function review(code: string, filePath?: string, language?: string) {
    loading.value = true
    error.value = ''
    try {
      result.value = await runCodeReview(code, filePath, language)
    } catch (e) {
      error.value = e instanceof Error ? e.message : '审查执行失败'
    } finally {
      loading.value = false
    }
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
    review, batchReview, reviewSimilarity, reviewCompat, loadRules,
    score, grouped,
  }
}