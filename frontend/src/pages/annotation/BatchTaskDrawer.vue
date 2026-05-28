<script setup lang="ts">
import type { AnnotationBatchListItem, AnnotationTaskList, AnnotationTaskListItem } from '../../api/annotation'
import AnnotationTaskWorkbench from './AnnotationTaskWorkbench.vue'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  taskList?: AnnotationTaskList | null
  loading: boolean
  page: number
  pageSize: number
  selectedRowKeys: number[]
  canAnnotate: boolean
  canTransfer: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  'page-change': [page: number]
  'selection-change': [keys: number[]]
  annotate: [task: AnnotationTaskListItem]
  transfer: [task: AnnotationTaskListItem]
  'batch-transfer': []
  reload: []
}>()

</script>

<template>
  <a-drawer
    :open="open"
    :title="batch ? `${batch.batch_name} / 任务列表` : '任务列表'"
    width="92vw"
    @close="emit('update:open', false)"
  >
    <div class="annotation-task-drawer">
      <AnnotationTaskWorkbench
        :task-list="taskList"
        :loading="loading"
        :page="page"
        :page-size="pageSize"
        :selected-row-keys="selectedRowKeys"
        :can-annotate="canAnnotate"
        :can-transfer="canTransfer"
        @page-change="(nextPage) => emit('page-change', nextPage)"
        @selection-change="(keys) => emit('selection-change', keys)"
        @annotate="(task) => emit('annotate', task)"
        @transfer="(task) => emit('transfer', task)"
        @batch-transfer="emit('batch-transfer')"
        @reload="emit('reload')"
      />
    </div>
  </a-drawer>
</template>
