<script setup lang="ts">
import { computed, h } from 'vue'
import {
  CheckCircleOutlined,
  EditOutlined,
  ReloadOutlined,
  SwapOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons-vue'
import type {
  AnnotationTaskList,
  AnnotationTaskListItem,
  AnnotationTaskScope,
  AnnotationTaskSortField,
  AnnotationTaskSortOrder,
} from '../../api/annotation'
import { shortBusinessCode } from '../../utils/businessCode'
import { cleanFieldDisplayName } from '../../utils/fieldLabels'

const SELECTION_COLUMN_WIDTH = 56
const TASK_CODE_COLUMN_WIDTH = 172
const STATUS_COLUMN_WIDTH = 88
const HANDLER_COLUMN_WIDTH = 112
const DISPLAY_FIELD_COLUMN_WIDTH = 180
const ACTION_COLUMN_WIDTH = 140

const props = defineProps<{
  taskList?: AnnotationTaskList | null
  loading: boolean
  page: number
  pageSize: number
  selectedRowKeys: number[]
  canAnnotate: boolean
  canTransfer: boolean
  canComplete?: boolean
  taskScope?: AnnotationTaskScope
  canToggleTaskScope?: boolean
  sortField?: AnnotationTaskSortField
  sortOrder?: AnnotationTaskSortOrder
}>()

const emit = defineEmits<{
  'page-change': [page: number]
  'selection-change': [keys: number[]]
  annotate: [task: AnnotationTaskListItem]
  transfer: [task: AnnotationTaskListItem]
  'batch-transfer': []
  complete: []
  'task-scope-change': [scope: AnnotationTaskScope]
  'sort-change': [field?: AnnotationTaskSortField, order?: AnnotationTaskSortOrder]
  reload: []
}>()

const rowSelection = computed(() => ({
  selectedRowKeys: props.selectedRowKeys,
  columnWidth: SELECTION_COLUMN_WIDTH,
  fixed: true,
  onChange: (keys: (string | number)[]) => emit('selection-change', keys.map(Number)),
}))

const taskTableScrollX = computed(() => {
  const displayFieldCount = props.taskList?.display_fields.length ?? 0
  return (
    SELECTION_COLUMN_WIDTH +
    TASK_CODE_COLUMN_WIDTH +
    STATUS_COLUMN_WIDTH +
    HANDLER_COLUMN_WIDTH +
    displayFieldCount * DISPLAY_FIELD_COLUMN_WIDTH +
    ACTION_COLUMN_WIDTH
  )
})
const normalizedTaskScope = computed<AnnotationTaskScope>(() => (props.taskScope === 'mine' ? 'mine' : 'all'))
const taskScopeText = computed(() => (normalizedTaskScope.value === 'mine' ? '当前：我的任务' : '当前：全部任务'))
const taskScopeButtonText = computed(() => (normalizedTaskScope.value === 'mine' ? '查看全部' : '查看我的'))
const taskScopeButtonIcon = computed(() => h(normalizedTaskScope.value === 'mine' ? TeamOutlined : UserOutlined))

function valueText(value: unknown) {
  if (value === null || value === undefined || value === '') return '-'
  return String(value)
}

function statusClass(record: AnnotationTaskListItem) {
  return `annotation-task-status-tag ${record.status}`
}

function tableSortOrder(field: AnnotationTaskSortField) {
  if (props.sortField !== field) return undefined
  return props.sortOrder === 'desc' ? 'descend' : 'ascend'
}

function isTaskSortField(value: string): value is AnnotationTaskSortField {
  return ['task_code', 'status', 'current_handler'].includes(value)
}

function handleTableChange(_pagination: unknown, _filters: unknown, sorter: unknown) {
  const normalizedSorter = Array.isArray(sorter)
    ? sorter.find((item) => item && typeof item === 'object' && 'order' in item && item.order)
    : sorter
  if (!normalizedSorter || typeof normalizedSorter !== 'object') {
    emit('sort-change')
    return
  }
  const item = normalizedSorter as { columnKey?: unknown; field?: unknown; order?: unknown }
  const field = String(item.columnKey || item.field || '')
  const order = item.order === 'descend' ? 'desc' : item.order === 'ascend' ? 'asc' : undefined
  if (!isTaskSortField(field) || !order) {
    emit('sort-change')
    return
  }
  emit('sort-change', field, order)
}

function toggleTaskScope() {
  emit('task-scope-change', normalizedTaskScope.value === 'mine' ? 'all' : 'mine')
}
</script>

<template>
  <div class="annotation-task-workbench">
    <div class="scene-list-toolbar">
      <div class="scene-list-title">
        <strong>标注工作台</strong>
        <span>共 {{ taskList?.total ?? 0 }} 条</span>
        <em v-if="taskScope" class="annotation-task-scope-hint">{{ taskScopeText }}</em>
      </div>
      <a-space class="annotation-toolbar-actions">
        <a-button v-if="canToggleTaskScope" :icon="taskScopeButtonIcon" @click="toggleTaskScope">
          {{ taskScopeButtonText }}
        </a-button>
        <a-button :icon="h(ReloadOutlined)" @click="emit('reload')">刷新</a-button>
        <a-button
          :disabled="!canTransfer || selectedRowKeys.length === 0"
          :icon="h(SwapOutlined)"
          @click="emit('batch-transfer')"
        >
          批量转交
        </a-button>
        <a-button
          v-if="canComplete !== undefined"
          type="primary"
          :disabled="!canComplete"
          :icon="h(CheckCircleOutlined)"
          @click="emit('complete')"
        >
          标注完成
        </a-button>
      </a-space>
    </div>
    <a-table
      class="scene-data-table annotation-task-table"
      size="small"
      row-key="id"
      :loading="loading"
      :data-source="taskList?.items ?? []"
      :row-selection="rowSelection"
      :pagination="false"
      :scroll="{ x: taskTableScrollX }"
      @change="handleTableChange"
    >
      <a-table-column
        key="task_code"
        title="任务编号"
        data-index="task_code"
        :width="TASK_CODE_COLUMN_WIDTH"
        fixed="left"
        align="center"
        :sorter="true"
        :sort-order="tableSortOrder('task_code')"
        class-name="annotation-task-business-cell"
      >
        <template #default="{ record }">
          <a-tooltip :title="record.task_code">
            <span class="annotation-task-code">{{ shortBusinessCode(record.task_code) }}</span>
          </a-tooltip>
        </template>
      </a-table-column>
      <a-table-column
        key="status"
        title="任务状态"
        data-index="status"
        :width="STATUS_COLUMN_WIDTH"
        fixed="left"
        align="center"
        :sorter="true"
        :sort-order="tableSortOrder('status')"
        class-name="annotation-task-business-cell"
      >
        <template #default="{ record }">
          <span :class="statusClass(record)">{{ record.status_label }}</span>
        </template>
      </a-table-column>
      <a-table-column
        key="current_handler"
        title="当前处理人"
        data-index="current_handler"
        :width="HANDLER_COLUMN_WIDTH"
        fixed="left"
        align="center"
        :sorter="true"
        :sort-order="tableSortOrder('current_handler')"
        class-name="annotation-task-business-cell annotation-task-business-boundary"
      >
        <template #default="{ record }">
          <a-tooltip :title="record.current_handler">
            <span class="annotation-task-handler">{{ record.current_handler || '-' }}</span>
          </a-tooltip>
        </template>
      </a-table-column>
      <a-table-column
        v-for="field in taskList?.display_fields ?? []"
        :key="field.source_field_name"
        :title="cleanFieldDisplayName(field.display_alias, field.source_field_name)"
        :width="DISPLAY_FIELD_COLUMN_WIDTH"
        class-name="annotation-task-display-cell"
      >
        <template #default="{ record }">
          <a-tooltip :title="valueText(record.sample_snapshot[field.source_field_name])">
            <span class="annotation-task-display-value">
              {{ valueText(record.sample_snapshot[field.source_field_name]) }}
            </span>
          </a-tooltip>
        </template>
      </a-table-column>
      <a-table-column title="操作" :width="ACTION_COLUMN_WIDTH" fixed="right" align="center" class-name="annotation-task-action-cell">
        <template #default="{ record }">
          <a-space>
            <a-button
              type="link"
              size="small"
              :disabled="!canAnnotate"
              :icon="h(EditOutlined)"
              @click="emit('annotate', record)"
            >
              标注
            </a-button>
            <a-button
              type="link"
              size="small"
              :disabled="!canTransfer"
              :icon="h(SwapOutlined)"
              @click="emit('transfer', record)"
            >
              转交
            </a-button>
          </a-space>
        </template>
      </a-table-column>
    </a-table>
    <a-pagination
      class="annotation-drawer-pagination"
      :current="page"
      :page-size="pageSize"
      :total="taskList?.total ?? 0"
      @change="(nextPage: number) => emit('page-change', nextPage)"
    />
  </div>
</template>
