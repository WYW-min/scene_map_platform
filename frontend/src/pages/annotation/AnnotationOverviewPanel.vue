<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AnnotationOverview } from '../../api/annotation'
import AnnotationItemAccuracyCard from './overview/AnnotationItemAccuracyCard.vue'
import AnnotationOverviewDetailModals from './overview/AnnotationOverviewDetailModals.vue'
import BatchCompletionCard from './overview/BatchCompletionCard.vue'
import BatchRecognitionAccuracyCard from './overview/BatchRecognitionAccuracyCard.vue'
import MyAnnotationSection from './overview/MyAnnotationSection.vue'
import OverviewPieCard from './overview/OverviewPieCard.vue'

type TaskScope = 'all' | 'mine'
const DEFAULT_DISPLAY_MODULES = [
  'overview_pie',
  'batch_completion',
  'batch_recognition_accuracy',
  'batch_annotation_item_accuracy',
]
const DASHBOARD_GRID_CONFIG: Record<string, { minWidth: number; weight: number }> = {
  overview_pie: { minWidth: 220, weight: 0.75 },
  batch_completion: { minWidth: 320, weight: 1.05 },
  batch_recognition_accuracy: { minWidth: 360, weight: 1.15 },
  batch_annotation_item_accuracy: { minWidth: 320, weight: 0.88 },
}

const props = defineProps<{
  overview: AnnotationOverview | null
  loading: boolean
  emptyText?: string
}>()

const emit = defineEmits<{
  'open-batch': [batchId: number, taskScope?: TaskScope]
}>()

const rankingDetailOpen = ref(false)
const recognitionDetailOpen = ref(false)
const itemAccuracyDetailOpen = ref(false)

const displayModules = computed(() => new Set(props.overview?.display_config?.display_modules ?? DEFAULT_DISPLAY_MODULES))
const visibleDashboardModules = computed(() => DEFAULT_DISPLAY_MODULES.filter((item) => displayModules.value.has(item)))
const dashboardGridStyle = computed(() => ({
  '--annotation-dashboard-grid-columns': visibleDashboardModules.value.length
    ? visibleDashboardModules.value
        .map((item) => {
          const config = DASHBOARD_GRID_CONFIG[item] ?? { minWidth: 260, weight: 1 }
          return `minmax(${config.minWidth}px, ${config.weight}fr)`
        })
        .join(' ')
    : '1fr',
}))
const rankings = computed(() =>
  props.overview?.batch_completion_rankings ?? [],
)
const recognitionRows = computed(() => props.overview?.batch_recognition_accuracy ?? [])
const annotationItemRows = computed(() => props.overview?.annotation_item_accuracy_by_batch ?? [])
const annotationItemLabels = computed(() => {
  const labels: string[] = []
  annotationItemRows.value.forEach((row) => {
    row.items.forEach((item) => {
      if (!labels.includes(item.item_label)) labels.push(item.item_label)
    })
  })
  return labels
})
const overviewPlaceholderText = computed(() =>
  props.loading && !props.overview ? '数据概览加载中...' : props.emptyText || '暂无数据概览',
)

function openBatch(batchId: number, scope: TaskScope = 'all') {
  emit('open-batch', batchId, scope)
}

function showModule(moduleCode: string) {
  return displayModules.value.has(moduleCode)
}
</script>

<template>
  <div class="annotation-overview" :aria-busy="loading">
    <div v-if="!overview" class="module-empty-state annotation-overview-state">
      {{ overviewPlaceholderText }}
    </div>

    <template v-else>
      <section class="annotation-overview-section annotation-dashboard-section">
        <div class="annotation-overview-section-head">
          <strong>大盘数据</strong>
        </div>
        <div class="annotation-dashboard-grid" :style="dashboardGridStyle">
          <OverviewPieCard v-if="showModule('overview_pie')" :overview="overview" />

          <BatchCompletionCard
            v-if="showModule('batch_completion')"
            :rankings="rankings"
            @show-detail="rankingDetailOpen = true"
          />

          <BatchRecognitionAccuracyCard
            v-if="showModule('batch_recognition_accuracy')"
            :rows="recognitionRows"
            @show-detail="recognitionDetailOpen = true"
          />

          <AnnotationItemAccuracyCard
            v-if="showModule('batch_annotation_item_accuracy')"
            :rows="annotationItemRows"
            :labels="annotationItemLabels"
            @show-detail="itemAccuracyDetailOpen = true"
            @open-batch="openBatch"
          />
        </div>
      </section>

      <MyAnnotationSection
        :my-metrics="overview.my_metrics"
        :batches="overview.my_task_batches"
        :loading="loading"
        @open-batch="(batchId) => openBatch(batchId, 'mine')"
      />

      <AnnotationOverviewDetailModals
        v-model:ranking-open="rankingDetailOpen"
        v-model:recognition-open="recognitionDetailOpen"
        v-model:item-accuracy-open="itemAccuracyDetailOpen"
        :rankings="rankings"
        :recognition-rows="recognitionRows"
        :annotation-item-rows="annotationItemRows"
        :annotation-item-labels="annotationItemLabels"
        @open-batch="openBatch"
      />
    </template>
  </div>
</template>
