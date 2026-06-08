<script setup lang="ts">
import { computed } from 'vue'
import type { AnnotationOverview } from '../../../api/annotation'
import { annotationItemToneClass, formatPercent } from './formatters'

type AnnotationItemAccuracyRow = AnnotationOverview['annotation_item_accuracy_by_batch'][number]

const ITEM_BATCH_PREVIEW_LIMIT = 5
const ITEM_LABEL_PREVIEW_LIMIT = 3

const props = defineProps<{
  rows: AnnotationItemAccuracyRow[]
  labels: string[]
}>()

const emit = defineEmits<{
  'show-detail': []
  'open-batch': [batchId: number]
}>()

const annotationItemPreviewRows = computed(() => props.rows.slice(0, ITEM_BATCH_PREVIEW_LIMIT))
const annotationItemPreviewLabels = computed(() => props.labels.slice(0, ITEM_LABEL_PREVIEW_LIMIT))
const hasItemAccuracyDetail = computed(
  () => props.rows.length > ITEM_BATCH_PREVIEW_LIMIT || props.labels.length > ITEM_LABEL_PREVIEW_LIMIT,
)
const annotationItemPreviewGridStyle = computed(() => ({
  gridTemplateColumns: `minmax(104px, 1fr) repeat(${Math.max(annotationItemPreviewLabels.value.length, 1)}, minmax(74px, 0.85fr))`,
}))
</script>

<template>
  <section class="annotation-dashboard-panel annotation-item-accuracy-panel">
    <div class="annotation-dashboard-panel-head">
      <strong>各批次标注项准确率</strong>
      <button v-if="hasItemAccuracyDetail" class="annotation-overview-clear" type="button" @click="emit('show-detail')">
        查看全部
      </button>
    </div>
    <div class="annotation-item-accuracy-board">
      <div class="annotation-item-accuracy-header" :style="annotationItemPreviewGridStyle">
        <span>批次</span>
        <span v-for="label in annotationItemPreviewLabels" :key="label">{{ label }}</span>
      </div>
      <div
        v-for="(row, index) in annotationItemPreviewRows"
        :key="row.batch_id"
        class="annotation-item-accuracy-row"
        :style="annotationItemPreviewGridStyle"
      >
        <button type="button" @click="emit('open-batch', row.batch_id)">
          <i v-if="index < 3">{{ index + 1 }}</i>
          <strong :title="row.batch_name">{{ row.batch_name }}</strong>
        </button>
        <div
          v-for="(label, itemIndex) in annotationItemPreviewLabels"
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
      <div v-if="rows.length === 0" class="annotation-overview-empty">暂无标注项准确率数据</div>
    </div>
  </section>
</template>
