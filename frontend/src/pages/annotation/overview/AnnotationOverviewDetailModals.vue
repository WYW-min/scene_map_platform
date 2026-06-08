<script setup lang="ts">
import { computed } from 'vue'
import type { AnnotationOverview } from '../../../api/annotation'
import { annotationItemToneClass, formatCount, formatPercent, nullablePercent, shortBatchCode } from './formatters'

type RankingRow = AnnotationOverview['batch_completion_rankings'][number]
type RecognitionRow = AnnotationOverview['batch_recognition_accuracy'][number]
type AnnotationItemAccuracyRow = AnnotationOverview['annotation_item_accuracy_by_batch'][number]

const props = defineProps<{
  rankingOpen: boolean
  recognitionOpen: boolean
  itemAccuracyOpen: boolean
  rankings: RankingRow[]
  recognitionRows: RecognitionRow[]
  annotationItemRows: AnnotationItemAccuracyRow[]
  annotationItemLabels: string[]
}>()

const emit = defineEmits<{
  'update:rankingOpen': [value: boolean]
  'update:recognitionOpen': [value: boolean]
  'update:itemAccuracyOpen': [value: boolean]
  'open-batch': [batchId: number]
}>()

const rankingModalOpen = computed({
  get: () => props.rankingOpen,
  set: (value: boolean) => emit('update:rankingOpen', value),
})
const recognitionModalOpen = computed({
  get: () => props.recognitionOpen,
  set: (value: boolean) => emit('update:recognitionOpen', value),
})
const itemAccuracyModalOpen = computed({
  get: () => props.itemAccuracyOpen,
  set: (value: boolean) => emit('update:itemAccuracyOpen', value),
})
const annotationItemFullGridStyle = computed(() => ({
  gridTemplateColumns: `minmax(160px, 1.1fr) repeat(${Math.max(props.annotationItemLabels.length, 1)}, minmax(116px, 1fr))`,
}))

function openBatch(batchId: number) {
  emit('open-batch', batchId)
}

</script>

<template>
  <a-modal
    v-if="rankingOpen"
    v-model:open="rankingModalOpen"
    title="各批次标注完成度"
    :width="980"
    :footer="null"
    wrap-class-name="annotation-overview-detail-modal-wrap"
  >
    <div class="annotation-overview-modal-board annotation-ranking-modal-board">
      <div class="annotation-ranking-header annotation-ranking-modal-header">
        <span>批次ID（简写）</span>
        <span>批次名称</span>
        <span>完成度</span>
        <span>批次条数</span>
        <span>已标注条数</span>
        <span>批次覆盖率</span>
      </div>
      <div
        v-for="item in rankings"
        :key="item.batch_id"
        class="annotation-ranking-row annotation-ranking-modal-row"
      >
        <span :title="item.batch_code">{{ shortBatchCode(item.batch_code) }}</span>
        <strong>{{ item.batch_name }}</strong>
        <em>
          {{ formatPercent(item.completion_rate ?? item.progress ?? 0) }}
          <i><b :style="{ width: `${item.completion_rate ?? item.progress ?? 0}%` }" /></i>
        </em>
        <span>{{ formatCount(item.task_total) }}条</span>
        <span>{{ formatCount(item.annotated_count) }}条</span>
        <span>{{ nullablePercent(item.coverage) }}</span>
      </div>
    </div>
  </a-modal>

  <a-modal
    v-if="recognitionOpen"
    v-model:open="recognitionModalOpen"
    title="各批次识别准确率"
    :width="820"
    :footer="null"
    wrap-class-name="annotation-overview-detail-modal-wrap"
  >
    <div class="annotation-overview-modal-board annotation-group-modal-board">
      <div class="annotation-group-modal-header">
        <span>批次ID</span>
        <span>样本数</span>
        <span>准确数</span>
        <span>识别准确率</span>
      </div>
      <div v-for="item in recognitionRows" :key="item.batch_id" class="annotation-group-modal-row">
        <strong :title="item.batch_code">{{ shortBatchCode(item.batch_code) }}</strong>
        <span>{{ formatCount(item.task_total) }}条</span>
        <span>{{ formatCount(item.pass_count) }}条</span>
        <em>
          {{ formatPercent(item.accuracy) }}
          <i><b :style="{ width: `${item.accuracy}%` }" /></i>
        </em>
      </div>
    </div>
  </a-modal>

  <a-modal
    v-if="itemAccuracyOpen"
    v-model:open="itemAccuracyModalOpen"
    title="各批次标注项准确率"
    :width="1080"
    :footer="null"
    wrap-class-name="annotation-overview-detail-modal-wrap"
  >
    <div class="annotation-overview-modal-board annotation-item-accuracy-modal-board">
      <div class="annotation-item-accuracy-header" :style="annotationItemFullGridStyle">
        <span>批次</span>
        <span v-for="label in annotationItemLabels" :key="label">{{ label }}</span>
      </div>
      <div
        v-for="(row, index) in annotationItemRows"
        :key="row.batch_id"
        class="annotation-item-accuracy-row"
        :style="annotationItemFullGridStyle"
      >
        <button type="button" @click="openBatch(row.batch_id)">
          <i v-if="index < 3">{{ index + 1 }}</i>
          <strong :title="row.batch_name">{{ row.batch_name }}</strong>
        </button>
        <div
          v-for="(label, itemIndex) in annotationItemLabels"
          :key="label"
          class="annotation-item-meter"
          :class="annotationItemToneClass(itemIndex)"
        >
          <template v-if="row.items.find((item) => item.item_label === label)">
            <span>{{ formatPercent(row.items.find((item) => item.item_label === label)?.accuracy ?? 0) }}</span>
            <em>
              <b
                :style="{
                  width: `${row.items.find((item) => item.item_label === label)?.accuracy ?? 0}%`,
                }"
              />
            </em>
          </template>
          <template v-else>
            <span>NA</span>
            <em><b style="width: 0" /></em>
          </template>
        </div>
      </div>
    </div>
  </a-modal>
</template>
