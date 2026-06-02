<script setup lang="ts">
import { computed, h } from 'vue'
import {
  PlusOutlined,
  ReloadOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons-vue'
import type { AnnotationBatchListItem, AnnotationBatchScope, AnnotationBatchStatus } from '../../api/annotation'
import ModuleEmptyState from '../../components/layout/ModuleEmptyState.vue'
import AnnotationBatchCard from './AnnotationBatchCard.vue'
import type { AnnotationBatchFilters } from './types'

const props = defineProps<{
  filters: AnnotationBatchFilters
  rows: AnnotationBatchListItem[]
  total: number
  page: number
  pageSize: number
  loading: boolean
  emptyText: string
  statusOptions: Array<{ value: AnnotationBatchStatus; label: string }>
  createdByOptions: Array<{ value: string; label: string }>
  updatedByOptions: Array<{ value: string; label: string }>
  batchScope: AnnotationBatchScope
  canCreate: boolean
  canPublish: boolean
  canCompleteBatch: boolean
  canCompletePersonal: boolean
  canQuality: boolean
  canClose: boolean
  canDelete: boolean
  currentUserId: string
  isAdmin: boolean
}>()

const emit = defineEmits<{
  (event: 'update:status', value: AnnotationBatchStatus | undefined): void
  (event: 'update:createdBy', value: string | undefined): void
  (event: 'update:updatedBy', value: string | undefined): void
  (event: 'update:keyword', value: string | undefined): void
  (event: 'batch-scope-change', value: AnnotationBatchScope): void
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
  (event: 'quality-detail', batch: AnnotationBatchListItem): void
  (event: 'close', batch: AnnotationBatchListItem): void
  (event: 'delete', batch: AnnotationBatchListItem): void
}>()

const statusValue = computed({
  get: () => props.filters.status,
  set: (value) => emit('update:status', value),
})
const createdByValue = computed({
  get: () => props.filters.createdBy,
  set: (value) => emit('update:createdBy', value?.trim() || undefined),
})
const updatedByValue = computed({
  get: () => props.filters.updatedBy,
  set: (value) => emit('update:updatedBy', value?.trim() || undefined),
})
const keywordValue = computed({
  get: () => props.filters.keyword,
  set: (value) => emit('update:keyword', value?.trim() || undefined),
})
const batchScopeButtonText = computed(() => (props.batchScope === 'mine' ? '查看全部' : '查看我的'))
const batchScopeButtonIcon = computed(() => h(props.batchScope === 'mine' ? TeamOutlined : UserOutlined))
const batchScopeText = computed(() => (props.batchScope === 'mine' ? '当前：我的批次' : '当前：全部批次'))

function rowIndex(index: number) {
  return (props.page - 1) * props.pageSize + index + 1
}

function toggleBatchScope() {
  emit('batch-scope-change', props.batchScope === 'mine' ? 'all' : 'mine')
}
</script>

<template>
  <div class="scene-filter-panel">
    <div class="annotation-filter-band">
      <label class="scene-filter-field">
        <span>批次状态</span>
        <a-select v-model:value="statusValue" allow-clear placeholder="选择状态">
          <a-select-option v-for="status in props.statusOptions" :key="status.value" :value="status.value">
            {{ status.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>创建人</span>
        <a-auto-complete
          v-model:value="createdByValue"
          allow-clear
          :options="props.createdByOptions"
          placeholder="选择或输入创建人"
        />
      </label>
      <label class="scene-filter-field">
        <span>更新人</span>
        <a-auto-complete
          v-model:value="updatedByValue"
          allow-clear
          :options="props.updatedByOptions"
          placeholder="选择或输入更新人"
        />
      </label>
      <label class="scene-filter-field">
        <span>关键词</span>
        <a-input v-model:value="keywordValue" placeholder="批次名称/编号" />
      </label>
      <a-space class="scene-filter-actions">
        <a-button @click="emit('query')">查询</a-button>
        <a-button @click="emit('reset')">重置</a-button>
        <a-button v-if="canCreate" type="primary" :icon="h(PlusOutlined)" @click="emit('create')">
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
        <em class="annotation-task-scope-hint">{{ batchScopeText }}</em>
      </div>
      <a-space class="annotation-toolbar-actions">
        <a-button :icon="batchScopeButtonIcon" @click="toggleBatchScope">{{ batchScopeButtonText }}</a-button>
        <a-button :icon="h(ReloadOutlined)" @click="emit('reload')">刷新</a-button>
      </a-space>
    </div>
    <ModuleEmptyState v-if="loading" compact description="标注批次加载中..." />
    <ModuleEmptyState v-else-if="!rows.length" compact :description="emptyText" />
    <div v-else class="annotation-batch-card-list">
      <AnnotationBatchCard
        v-for="(record, index) in rows"
        :key="record.id"
        :record="record"
        :row-index="rowIndex(index)"
        :can-publish="canPublish"
        :can-complete-batch="canCompleteBatch"
        :can-complete-personal="canCompletePersonal"
        :can-quality="canQuality"
        :can-close="canClose"
        :can-delete="canDelete"
        :current-user-id="currentUserId"
        :is-admin="isAdmin"
        @open-tasks="(batch) => emit('open-tasks', batch)"
        @open-assignment-summary="(batch) => emit('open-assignment-summary', batch)"
        @publish="(batch) => emit('publish', batch)"
        @complete="(batch) => emit('complete', batch)"
        @quality="(batch) => emit('quality', batch)"
        @quality-detail="(batch) => emit('quality-detail', batch)"
        @close="(batch) => emit('close', batch)"
        @delete="(batch) => emit('delete', batch)"
      />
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
