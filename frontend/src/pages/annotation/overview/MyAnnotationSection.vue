<script setup lang="ts">
import { computed } from 'vue'
import {
  CheckCircleOutlined,
  FileSearchOutlined,
  HourglassOutlined,
  RiseOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons-vue'
import dayjs from 'dayjs'
import type { AnnotationOverview } from '../../../api/annotation'
import { formatCount, formatPercent, nullablePercent } from './formatters'

type MyTaskBatch = AnnotationOverview['my_task_batches'][number]
type MyTaskTableRow = MyTaskBatch | { __placeholder: true; __placeholder_key: string }

const MY_TASK_MIN_ROWS = 6
const MY_TASK_ROW_HEIGHT = 42

const props = defineProps<{
  myMetrics?: AnnotationOverview['my_metrics']
  batches: MyTaskBatch[]
  loading: boolean
}>()

const emit = defineEmits<{
  'open-batch': [batchId: number]
}>()

const myTaskRows = computed<MyTaskTableRow[]>(() => {
  const rows: MyTaskTableRow[] = [...props.batches]
  const missing = Math.max(MY_TASK_MIN_ROWS - rows.length, 0)
  for (let index = 0; index < missing; index += 1) {
    rows.push({ __placeholder: true, __placeholder_key: `empty-${index}` })
  }
  return rows
})
const myTaskTableScroll = { x: 'max-content', y: MY_TASK_MIN_ROWS * MY_TASK_ROW_HEIGHT }
const myTaskTableLocale = { emptyText: '暂无分配给我的标注任务' }

const myMetricCards = computed(() => [
  {
    label: '被分配任务数',
    value: formatCount(props.myMetrics?.assigned_tasks ?? 0),
    unit: '条',
    icon: FileSearchOutlined,
  },
  {
    label: '已标注任务数',
    value: formatCount(props.myMetrics?.annotated_tasks ?? 0),
    unit: '条',
    icon: CheckCircleOutlined,
  },
  {
    label: '待完成任务数',
    value: formatCount(props.myMetrics?.pending_tasks ?? 0),
    unit: '条',
    icon: HourglassOutlined,
  },
  {
    label: '任务完成率',
    value: formatCount(props.myMetrics?.completion_rate ?? 0),
    unit: '%',
    icon: RiseOutlined,
  },
  {
    label: '质检合格率',
    value: props.myMetrics?.quality_pass_rate === null || props.myMetrics?.quality_pass_rate === undefined
      ? 'NA'
      : formatCount(props.myMetrics.quality_pass_rate),
    unit: props.myMetrics?.quality_pass_rate === null || props.myMetrics?.quality_pass_rate === undefined ? '' : '%',
    icon: SafetyCertificateOutlined,
  },
])

function openBatch(batchId: number) {
  emit('open-batch', batchId)
}

function myTaskRowKey(record: MyTaskTableRow) {
  return isMyTaskPlaceholder(record) ? record.__placeholder_key : record.batch_id
}

function isMyTaskPlaceholder(record: MyTaskTableRow): record is { __placeholder: true; __placeholder_key: string } {
  return '__placeholder' in record
}

function formatDate(value: string) {
  const parsed = dayjs(value)
  return parsed.isValid() ? parsed.format('YYYY-MM-DD') : value
}
</script>

<template>
  <section class="annotation-overview-section annotation-my-section">
    <div class="annotation-overview-section-head">
      <strong>我的标注</strong>
    </div>
    <div class="annotation-my-metrics">
      <div v-for="metric in myMetricCards" :key="metric.label" class="annotation-my-metric-card">
        <div class="annotation-my-metric-label">
          <span class="annotation-my-metric-icon">
            <component :is="metric.icon" />
          </span>
          <span>{{ metric.label }}</span>
        </div>
        <strong>
          {{ metric.value }}
          <small v-if="metric.unit">{{ metric.unit }}</small>
        </strong>
      </div>
    </div>

    <section class="annotation-my-task-panel">
      <a-table
        class="scene-data-table annotation-my-task-table"
        size="small"
        :row-key="myTaskRowKey"
        :data-source="myTaskRows"
        :pagination="false"
        :loading="loading"
        :locale="myTaskTableLocale"
        :scroll="myTaskTableScroll"
      >
        <a-table-column title="序号" data-index="index" :width="72">
          <template #default="{ record, index }">
            <strong v-if="!isMyTaskPlaceholder(record)" class="annotation-row-index">
              {{ String(index + 1).padStart(2, '0') }}
            </strong>
          </template>
        </a-table-column>
        <a-table-column title="批次" data-index="batch_name" :width="190">
          <template #default="{ record }">
            <button
              v-if="!isMyTaskPlaceholder(record)"
              class="annotation-overview-batch-link"
              type="button"
              @click="openBatch(record.batch_id)"
            >
              {{ record.batch_name }}
            </button>
          </template>
        </a-table-column>
        <a-table-column title="创建人" data-index="created_by" :width="110">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : record.created_by }}</template>
        </a-table-column>
        <a-table-column title="创建时间" data-index="created_at" :width="130">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatDate(record.created_at) }}</template>
        </a-table-column>
        <a-table-column title="被分配任务条数" data-index="assigned_count" :width="130">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatCount(record.assigned_count) }}</template>
        </a-table-column>
        <a-table-column title="标注条数" data-index="annotated_count" :width="110">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatCount(record.annotated_count) }}</template>
        </a-table-column>
        <a-table-column title="批次状态" data-index="status_label" :width="120">
          <template #default="{ record }">
            <span v-if="!isMyTaskPlaceholder(record)" class="annotation-status" :class="record.status">
              {{ record.status_label }}
            </span>
          </template>
        </a-table-column>
        <a-table-column title="完成度" data-index="completion_rate" :width="100">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatPercent(record.completion_rate) }}</template>
        </a-table-column>
        <a-table-column title="质检合格率" data-index="quality_pass_rate" :width="110">
          <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : nullablePercent(record.quality_pass_rate) }}</template>
        </a-table-column>
        <a-table-column title="操作" :width="100">
          <template #default="{ record }">
            <button
              v-if="!isMyTaskPlaceholder(record)"
              class="annotation-overview-detail-link"
              type="button"
              @click="openBatch(record.batch_id)"
            >
              查看详情
            </button>
          </template>
        </a-table-column>
      </a-table>
    </section>
  </section>
</template>
