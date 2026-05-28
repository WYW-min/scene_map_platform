<script setup lang="ts">
import { computed, h } from 'vue'
import { BellOutlined } from '@ant-design/icons-vue'
import type {
  AnnotationBatchAssignmentSummary,
  AnnotationBatchListItem,
} from '../../api/annotation'
import { showFeatureUnavailable } from '../../utils/featureUnavailable'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  summary?: AnnotationBatchAssignmentSummary | null
  loading: boolean
  currentUserId?: string
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
}>()

const displaySummary = computed(() => props.summary)
const totalProgress = computed(() => progressText(displaySummary.value?.progress ?? props.batch?.progress ?? 0))
const myTaskTotal = computed(() => displaySummary.value?.my_task_total ?? props.batch?.my_task_total ?? 0)
const myAnnotatedCount = computed(() => displaySummary.value?.my_annotated_count ?? props.batch?.my_annotated_count ?? 0)
const myProgress = computed(() => displaySummary.value?.my_progress ?? props.batch?.my_progress ?? 0)
const myProgressSummary = computed(() =>
  myTaskTotal.value > 0 ? `${myAnnotatedCount.value}/${myTaskTotal.value}` : '暂未分配',
)

function progressText(value?: number) {
  return `${Math.round(Number(value || 0))}%`
}

function assignmentRowClassName(record: { handler_id?: string }) {
  return record.handler_id && record.handler_id === props.currentUserId ? 'annotation-assignment-row-mine' : ''
}
</script>

<template>
  <a-modal
    :open="open"
    :footer="null"
    :width="820"
    wrap-class-name="annotation-assignment-modal-wrap"
    @cancel="emit('update:open', false)"
  >
    <div class="annotation-assignment-modal">
      <div class="annotation-assignment-head">
        <h3>批次分配详情 - {{ batch?.batch_name || '-' }}</h3>
        <div>
          <span>批次编号：<strong>{{ batch?.batch_code || '-' }}</strong></span>
        </div>
        <div class="annotation-assignment-summary-grid">
          <div class="annotation-assignment-summary-card">
            <span>总任务进度</span>
            <strong>{{ displaySummary?.annotated_count ?? batch?.annotated_count ?? 0 }}/{{ displaySummary?.task_total ?? batch?.task_total ?? 0 }}</strong>
            <em>{{ totalProgress }}</em>
          </div>
          <div class="annotation-assignment-summary-card annotation-assignment-summary-card-mine">
            <span>我的任务进度</span>
            <strong>{{ myProgressSummary }}</strong>
            <em>{{ progressText(myProgress) }}</em>
          </div>
        </div>
      </div>
      <a-table
        class="scene-data-table annotation-assignment-table"
        size="small"
        row-key="handler_id"
        :loading="loading"
        :pagination="false"
        :data-source="displaySummary?.items ?? []"
        :row-class-name="assignmentRowClassName"
        :locale="{ emptyText: '暂无分配数据' }"
      >
        <a-table-column title="标注人员" data-index="handler_name" :width="180" />
        <a-table-column title="分配条数" data-index="assigned_count" :width="120" align="center" />
        <a-table-column title="已完成条数" data-index="annotated_count" :width="130" align="center" />
        <a-table-column title="完成进度" :width="220" align="center">
          <template #default="{ record }">
            <div class="annotation-assignment-progress">
              <a-progress :percent="Math.round(record.progress || 0)" size="small" />
              <span>{{ progressText(record.progress) }}</span>
            </div>
          </template>
        </a-table-column>
        <a-table-column title="操作" :width="100" align="center">
          <template #default>
            <a-button
              class="annotation-remind-button"
              size="small"
              :icon="h(BellOutlined)"
              @click="showFeatureUnavailable"
            >
              催促
            </a-button>
          </template>
        </a-table-column>
      </a-table>
    </div>
  </a-modal>
</template>
