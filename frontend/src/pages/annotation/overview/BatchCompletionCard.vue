<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { AnnotationOverview } from '../../../api/annotation'
import { formatCount, formatPercent, nullablePercent } from './formatters'

type RankingRow = AnnotationOverview['batch_completion_rankings'][number]

const RANKING_PREVIEW_MIN_ROWS = 5
const RANKING_PREVIEW_ROW_HEIGHT = 38
const RANKING_PREVIEW_ROW_GAP = 8
const RANKING_PREVIEW_HEADER_HEIGHT = 30

const props = defineProps<{
  rankings: RankingRow[]
}>()

const emit = defineEmits<{
  'show-detail': []
}>()

const rankingBoardRef = ref<HTMLDivElement | null>(null)
const rankingPreviewLimit = ref(RANKING_PREVIEW_MIN_ROWS)
let rankingResizeObserver: ResizeObserver | null = null

const rankingPreviewRows = computed(() => props.rankings.slice(0, rankingPreviewLimit.value))
const hasRankingDetail = computed(() => props.rankings.length > rankingPreviewRows.value.length)

onMounted(() => {
  initRankingPreviewObserver()
  window.addEventListener('resize', updateRankingPreviewLimit)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', updateRankingPreviewLimit)
  rankingResizeObserver?.disconnect()
})

watch(
  () => props.rankings,
  () => {
    void nextTick(updateRankingPreviewLimit)
  },
  { deep: true },
)

async function initRankingPreviewObserver() {
  await nextTick()
  updateRankingPreviewLimit()
  if (!rankingBoardRef.value || typeof ResizeObserver === 'undefined') return
  rankingResizeObserver?.disconnect()
  rankingResizeObserver = new ResizeObserver(() => updateRankingPreviewLimit())
  rankingResizeObserver.observe(rankingBoardRef.value)
}

function updateRankingPreviewLimit() {
  const board = rankingBoardRef.value
  if (!board) return
  const availableHeight = board.clientHeight - RANKING_PREVIEW_HEADER_HEIGHT
  if (availableHeight <= 0) return
  const rowSlot = RANKING_PREVIEW_ROW_HEIGHT + RANKING_PREVIEW_ROW_GAP
  const nextLimit = Math.max(
    RANKING_PREVIEW_MIN_ROWS,
    Math.floor((availableHeight + RANKING_PREVIEW_ROW_GAP) / rowSlot),
  )
  rankingPreviewLimit.value = nextLimit
}
</script>

<template>
  <section class="annotation-dashboard-panel annotation-ranking-panel">
    <div class="annotation-dashboard-panel-head">
      <strong>各批次标注完成度</strong>
      <span class="annotation-dashboard-head-actions">
        <button v-if="hasRankingDetail" class="annotation-overview-clear" type="button" @click="emit('show-detail')">
          查看全部
        </button>
      </span>
    </div>
    <div ref="rankingBoardRef" class="annotation-ranking-board">
      <div class="annotation-ranking-header annotation-ranking-preview-header">
        <span>批次</span>
        <span>完成度</span>
        <span>批次条数</span>
        <span>已标注条数</span>
        <span>批次覆盖率</span>
      </div>
      <div
        v-for="item in rankingPreviewRows"
        :key="item.batch_id"
        class="annotation-ranking-row annotation-ranking-preview-row"
      >
        <strong :title="item.batch_name">{{ item.batch_name }}</strong>
        <em>
          {{ formatPercent(item.completion_rate ?? item.progress ?? 0) }}
          <i><b :style="{ width: `${item.completion_rate ?? item.progress ?? 0}%` }" /></i>
        </em>
        <span class="annotation-ranking-count-cell">{{ formatCount(item.task_total) }}条</span>
        <span class="annotation-ranking-count-cell">{{ formatCount(item.annotated_count) }}条</span>
        <span class="annotation-ranking-coverage-cell">{{ nullablePercent(item.coverage) }}</span>
      </div>
      <div v-if="rankings.length === 0" class="annotation-overview-empty">暂无批次数据</div>
    </div>
  </section>
</template>
