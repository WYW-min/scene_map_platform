<script setup lang="ts">
import { computed, h } from 'vue'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  ExperimentOutlined,
  FileSearchOutlined,
  PlusOutlined,
  ReloadOutlined,
  SendOutlined,
} from '@ant-design/icons-vue'
import type { AnnotationBatchListItem, AnnotationBatchStatus } from '../../api/annotation'
import ModuleEmptyState from '../../components/layout/ModuleEmptyState.vue'
import { shortBusinessCode } from '../../utils/businessCode'
import ConditionExpression from './ConditionExpression.vue'
import type { AnnotationBatchFilters } from './types'

const props = defineProps<{
  filters: AnnotationBatchFilters
  rows: AnnotationBatchListItem[]
  total: number
  page: number
  pageSize: number
  loading: boolean
  emptyText: string
  canCreate: boolean
  canPublish: boolean
  canComplete: boolean
  canQuality: boolean
  canClose: boolean
  canDelete: boolean
  currentUserId: string
  isAdmin: boolean
}>()

const emit = defineEmits<{
  (event: 'update:status', value: AnnotationBatchStatus | undefined): void
  (event: 'update:createdBy', value: string | undefined): void
  (event: 'update:keyword', value: string | undefined): void
  (event: 'query'): void
  (event: 'reset'): void
  (event: 'create'): void
  (event: 'reload'): void
  (event: 'page-change', page: number): void
  (event: 'open-tasks', batch: AnnotationBatchListItem): void
  (event: 'open-assignment-summary', batch: AnnotationBatchListItem): void
  (event: 'publish', batch: AnnotationBatchListItem): void
  (event: 'complete', batch: AnnotationBatchListItem): void
  (event: 'quality', batch: AnnotationBatchListItem): void
  (event: 'close', batch: AnnotationBatchListItem): void
  (event: 'delete', batch: AnnotationBatchListItem): void
}>()

const statusOptions = [
  { value: 'unpublished', label: '未发布' },
  { value: 'in_progress', label: '进行中' },
  { value: 'annotation_completed', label: '标注完成' },
  { value: 'rejected', label: '已打回' },
  { value: 'quality_completed', label: '质检完成' },
  { value: 'closed', label: '已关闭' },
] satisfies Array<{ value: AnnotationBatchStatus; label: string }>

const statusValue = computed({
  get: () => props.filters.status,
  set: (value) => emit('update:status', value),
})
const createdByValue = computed({
  get: () => props.filters.createdBy,
  set: (value) => emit('update:createdBy', value?.trim() || undefined),
})
const keywordValue = computed({
  get: () => props.filters.keyword,
  set: (value) => emit('update:keyword', value?.trim() || undefined),
})

function statusClass(status: string) {
  return `annotation-status ${status}`
}

function rowIndex(index: number) {
  return (props.page - 1) * props.pageSize + index + 1
}

function formatDateTime(value: string) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

function totalProgressText(record: AnnotationBatchListItem) {
  return `${record.annotated_count}/${record.task_total}`
}

function myProgressText(record: AnnotationBatchListItem) {
  if (record.my_task_total <= 0) return '暂未分配'
  return `${record.my_annotated_count}/${record.my_task_total}`
}

function annotatorText(record: AnnotationBatchListItem) {
  return record.annotator_count > 0 ? `${record.annotator_count} 人` : '-'
}

function sampleConditionText(record: AnnotationBatchListItem) {
  return record.sample_condition_count > 0 ? `${record.sample_condition_count} 条` : '无筛选条件'
}

function sampleTotalText(record: AnnotationBatchListItem) {
  return `${record.task_total} 条`
}

function isBatchOwner(record: AnnotationBatchListItem) {
  return Boolean(props.currentUserId && record.created_by_id === props.currentUserId)
}

function canCompleteRecord(record: AnnotationBatchListItem) {
  return (props.canComplete && (props.isAdmin || isBatchOwner(record))) || record.my_task_total > 0
}

function canCloseRecord(record: AnnotationBatchListItem) {
  return record.status === 'in_progress' && props.canClose
}

function hasPrimaryAction(record: AnnotationBatchListItem) {
  return (
    record.status === 'unpublished'
    || record.status === 'annotation_completed'
    || (['in_progress', 'rejected'].includes(record.status) && canCompleteRecord(record))
  )
}
</script>

<template>
  <div class="scene-filter-panel">
    <div class="annotation-filter-band">
      <label class="scene-filter-field">
        <span>批次状态</span>
        <a-select v-model:value="statusValue" allow-clear placeholder="全部状态">
          <a-select-option v-for="status in statusOptions" :key="status.value" :value="status.value">
            {{ status.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>创建人</span>
        <a-input v-model:value="createdByValue" placeholder="输入创建人" />
      </label>
      <label class="scene-filter-field">
        <span>关键词</span>
        <a-input v-model:value="keywordValue" placeholder="批次名称/编号" />
      </label>
      <a-space class="scene-filter-actions">
        <a-button @click="emit('query')">查询</a-button>
        <a-button @click="emit('reset')">重置</a-button>
        <a-button type="primary" :disabled="!canCreate" :icon="h(PlusOutlined)" @click="emit('create')">
          新建批次
        </a-button>
      </a-space>
    </div>
  </div>

  <div class="scene-table-band">
    <div class="scene-list-toolbar">
      <div class="scene-list-title">
        <strong>标注批次</strong>
        <span>共 {{ total }} 条</span>
      </div>
      <a-button :icon="h(ReloadOutlined)" @click="emit('reload')">刷新</a-button>
    </div>
    <ModuleEmptyState v-if="loading" compact description="标注批次加载中..." />
    <ModuleEmptyState v-else-if="!rows.length" compact :description="emptyText" />
    <div v-else class="annotation-batch-card-list">
      <article
        v-for="(record, index) in rows"
        :key="record.id"
        class="annotation-batch-card-row"
        role="button"
        tabindex="0"
        @click="emit('open-tasks', record)"
        @keydown.enter.prevent="emit('open-tasks', record)"
        @keydown.space.prevent="emit('open-tasks', record)"
      >
        <div class="annotation-batch-index">{{ rowIndex(index) }}</div>
        <button
          v-if="canCloseRecord(record)"
          class="annotation-subtle-close-action"
          type="button"
          @click.stop="emit('close', record)"
        >
          <CloseCircleOutlined />
          <span>关闭</span>
        </button>

        <div class="annotation-batch-name-cell">
          <span class="annotation-name-button">{{ record.batch_name }}</span>
          <a-tooltip :title="record.batch_code">
            <span class="annotation-code">{{ shortBusinessCode(record.batch_code) }}</span>
          </a-tooltip>
          <a-tooltip v-if="record.description" :title="record.description">
            <span class="annotation-batch-description">{{ record.description }}</span>
          </a-tooltip>
        </div>

        <div class="annotation-batch-attribute-group">
          <div class="annotation-batch-info-item">
            <span>标注人员数</span>
            <strong>{{ annotatorText(record) }}</strong>
          </div>
          <div class="annotation-batch-info-item">
            <span>样本条件</span>
            <a-popover
              v-if="record.sample_condition_count > 0"
              trigger="hover"
              placement="top"
              overlay-class-name="annotation-condition-expression-popover"
            >
              <template #content>
                <ConditionExpression :conditions="record.sample_conditions" popover />
              </template>
              <strong class="annotation-batch-condition-link">{{ sampleConditionText(record) }}</strong>
            </a-popover>
            <strong v-else>{{ sampleConditionText(record) }}</strong>
          </div>
          <div class="annotation-batch-info-item">
            <span>样本条数</span>
            <strong>{{ sampleTotalText(record) }}</strong>
          </div>
          <div class="annotation-batch-info-item">
            <span>创建信息</span>
            <strong>{{ record.created_by || '-' }}</strong>
            <strong>{{ formatDateTime(record.created_at) }}</strong>
          </div>
          <div class="annotation-batch-info-item">
            <span>最近更新</span>
            <strong>{{ record.updated_by || '-' }}</strong>
            <strong>{{ formatDateTime(record.updated_at) }}</strong>
          </div>
        </div>

        <button
          class="annotation-batch-progress-card"
          type="button"
          title="查看批次分配详情"
          @click.stop="emit('open-assignment-summary', record)"
        >
          <div class="annotation-batch-progress-block">
            <div class="annotation-batch-progress-meta">
              <span>总任务进度</span>
              <strong>{{ totalProgressText(record) }}</strong>
            </div>
            <div class="annotation-batch-progress-line">
              <a-progress :percent="record.progress" size="small" :show-info="false" />
              <em>{{ Math.round(record.progress || 0) }}%</em>
            </div>
          </div>
          <div class="annotation-batch-progress-block annotation-batch-progress-block-mine">
            <div class="annotation-batch-progress-meta">
              <span>我的任务进度</span>
              <strong>{{ myProgressText(record) }}</strong>
            </div>
            <div class="annotation-batch-progress-line">
              <a-progress :percent="record.my_progress" size="small" :show-info="false" />
              <em>{{ Math.round(record.my_progress || 0) }}%</em>
            </div>
          </div>
        </button>

        <div class="annotation-batch-status-actions">
          <div class="annotation-batch-status-line">
            <span>当前状态</span>
            <strong :class="statusClass(record.status)">{{ record.status_label }}</strong>
          </div>
          <a-space class="annotation-action-buttons" @click.stop>
            <a-button size="small" :icon="h(FileSearchOutlined)" @click="emit('open-tasks', record)">
              任务
            </a-button>
            <a-button
              v-if="record.status === 'unpublished'"
              size="small"
              :disabled="!canPublish"
              :icon="h(SendOutlined)"
              @click="emit('publish', record)"
            >
              发布
            </a-button>
            <a-button
              v-if="
                ['in_progress', 'rejected'].includes(record.status)
                && canCompleteRecord(record)
              "
              size="small"
              :icon="h(CheckCircleOutlined)"
              @click="emit('complete', record)"
            >
              完成
            </a-button>
            <a-button
              v-if="record.status === 'annotation_completed'"
              size="small"
              :disabled="!canQuality"
              :icon="h(ExperimentOutlined)"
              @click="emit('quality', record)"
            >
              质检
            </a-button>
            <span
              v-if="!hasPrimaryAction(record)"
              class="annotation-action-placeholder"
              aria-hidden="true"
            />
            <a-button
              size="small"
              danger
              :disabled="!canDelete"
              :icon="h(DeleteOutlined)"
              @click="emit('delete', record)"
            >
              删除
            </a-button>
          </a-space>
        </div>
      </article>
    </div>
    <a-pagination
      class="annotation-pagination"
      :current="page"
      :page-size="pageSize"
      :total="total"
      @change="(nextPage: number) => emit('page-change', nextPage)"
    />
  </div>
</template>
