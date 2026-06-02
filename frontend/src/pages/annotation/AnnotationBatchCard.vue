<script setup lang="ts">
import { computed, h } from 'vue'
import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  ExperimentOutlined,
  FileSearchOutlined,
  SendOutlined,
} from '@ant-design/icons-vue'
import type { AnnotationBatchListItem } from '../../api/annotation'
import { shortBusinessCode } from '../../utils/businessCode'
import {
  annotationAnnotatorText,
  annotationMyProgressText,
  annotationReworkRoundText,
  annotationSampleConditionText,
  annotationSampleTotalText,
  annotationStatusClass,
  annotationTotalProgressText,
  formatAnnotationDateTime,
} from './batchDisplay'
import ConditionExpression from './ConditionExpression.vue'

const props = withDefaults(defineProps<{
  record?: AnnotationBatchListItem | null
  rowIndex?: number | string
  mode?: 'list' | 'detail'
  canPublish?: boolean
  canCompleteBatch?: boolean
  canCompletePersonal?: boolean
  canQuality?: boolean
  canClose?: boolean
  canDelete?: boolean
  currentUserId?: string
  isAdmin?: boolean
  busy?: boolean
}>(), {
  record: null,
  rowIndex: '',
  mode: 'list',
  canPublish: false,
  canCompleteBatch: false,
  canCompletePersonal: false,
  canQuality: false,
  canClose: false,
  canDelete: false,
  currentUserId: '',
  isAdmin: false,
  busy: false,
})

const emit = defineEmits<{
  (event: 'open-tasks', batch: AnnotationBatchListItem): void
  (event: 'open-assignment-summary', batch: AnnotationBatchListItem): void
  (event: 'publish', batch: AnnotationBatchListItem): void
  (event: 'complete', batch: AnnotationBatchListItem): void
  (event: 'quality', batch: AnnotationBatchListItem): void
  (event: 'quality-detail', batch: AnnotationBatchListItem): void
  (event: 'close', batch: AnnotationBatchListItem): void
  (event: 'delete', batch: AnnotationBatchListItem): void
  (event: 'back'): void
}>()

type BatchCardRecordEvent =
  | 'open-tasks'
  | 'open-assignment-summary'
  | 'publish'
  | 'complete'
  | 'quality'
  | 'quality-detail'
  | 'close'
  | 'delete'

const isDetail = computed(() => props.mode === 'detail')
const isList = computed(() => props.mode === 'list')
const isBatchOwner = computed(() => Boolean(props.currentUserId && props.record?.created_by_id === props.currentUserId))
const canCompleteRecord = computed(() =>
  Boolean(
    (props.canCompleteBatch && (props.isAdmin || isBatchOwner.value))
    || (props.canCompletePersonal && (props.record?.my_task_total ?? 0) > 0),
  ),
)
const canCloseRecord = computed(() => props.record?.status === 'in_progress' && props.canClose)
const hasPrimaryAction = computed(() => {
  const status = props.record?.status
  return (
    status === 'unpublished'
    || status === 'annotation_completed'
    || status === 'quality_completed'
    || (['in_progress', 'rejected'].includes(status || '') && canCompleteRecord.value)
  )
})

function emitWithRecord(event: BatchCardRecordEvent) {
  if (!props.record) return
  if (event === 'open-tasks') emit('open-tasks', props.record)
  else if (event === 'open-assignment-summary') emit('open-assignment-summary', props.record)
  else if (event === 'publish') emit('publish', props.record)
  else if (event === 'complete') emit('complete', props.record)
  else if (event === 'quality') emit('quality', props.record)
  else if (event === 'quality-detail') emit('quality-detail', props.record)
  else if (event === 'close') emit('close', props.record)
  else emit('delete', props.record)
}

function openTasks() {
  if (!isList.value) return
  emitWithRecord('open-tasks')
}
</script>

<template>
  <article
    class="annotation-batch-card-row"
    :class="{ 'annotation-batch-detail-row': isDetail }"
    :aria-busy="busy"
    :role="isList ? 'button' : undefined"
    :tabindex="isList ? 0 : undefined"
    @click="openTasks"
    @keydown.enter.prevent="openTasks"
    @keydown.space.prevent="openTasks"
  >
    <div class="annotation-batch-index">{{ isDetail ? '' : rowIndex }}</div>
    <button
      v-if="isList && canCloseRecord"
      class="annotation-subtle-close-action"
      type="button"
      @click.stop="emitWithRecord('close')"
    >
      <CloseCircleOutlined />
      <span>关闭</span>
    </button>
    <button
      v-if="isDetail && record?.status === 'in_progress' && canClose"
      class="annotation-subtle-close-action"
      type="button"
      disabled
    >
      <CloseCircleOutlined />
      <span>关闭</span>
    </button>
    <button
      v-if="record?.status === 'rejected'"
      class="annotation-subtle-close-action annotation-subtle-detail-action"
      type="button"
      @click.stop="emitWithRecord('quality-detail')"
    >
      <FileSearchOutlined />
      <span>详情</span>
    </button>

    <div class="annotation-batch-name-cell">
      <span class="annotation-name-button">{{ record?.batch_name || '-' }}</span>
      <a-tooltip :title="record?.batch_code">
        <span class="annotation-code">{{ shortBusinessCode(record?.batch_code) }}</span>
      </a-tooltip>
      <a-tooltip v-if="record?.description" :title="record.description">
        <span class="annotation-batch-description">{{ record.description }}</span>
      </a-tooltip>
    </div>

    <div class="annotation-batch-attribute-group">
      <div class="annotation-batch-info-item">
        <span>标注人员数</span>
        <strong>{{ annotationAnnotatorText(record) }}</strong>
      </div>
      <div class="annotation-batch-info-item">
        <span>样本条件</span>
        <a-popover
          v-if="record && record.sample_condition_count > 0"
          trigger="hover"
          placement="top"
          overlay-class-name="annotation-condition-expression-popover"
        >
          <template #content>
            <ConditionExpression :conditions="record.sample_conditions" popover />
          </template>
          <strong class="annotation-batch-condition-link">{{ annotationSampleConditionText(record) }}</strong>
        </a-popover>
        <strong v-else>{{ annotationSampleConditionText(record) }}</strong>
      </div>
      <div class="annotation-batch-info-item">
        <span>样本条数</span>
        <strong>{{ annotationSampleTotalText(record) }}</strong>
      </div>
      <div class="annotation-batch-info-item">
        <span>创建信息</span>
        <strong>{{ record?.created_by || '-' }}</strong>
        <strong>{{ formatAnnotationDateTime(record?.created_at) }}</strong>
      </div>
      <div class="annotation-batch-info-item">
        <span>最近更新</span>
        <strong>{{ record?.updated_by || '-' }}</strong>
        <strong>{{ formatAnnotationDateTime(record?.updated_at) }}</strong>
      </div>
    </div>

    <button
      v-if="isList"
      class="annotation-batch-progress-card"
      type="button"
      title="查看批次分配详情"
      @click.stop="emitWithRecord('open-assignment-summary')"
    >
      <div class="annotation-batch-progress-block">
        <div class="annotation-batch-progress-meta">
          <span>总任务进度</span>
          <em v-if="annotationReworkRoundText(record)" class="annotation-rework-round">
            {{ annotationReworkRoundText(record) }}
          </em>
          <strong>{{ annotationTotalProgressText(record) }}</strong>
        </div>
        <div class="annotation-batch-progress-line">
          <a-progress :percent="record?.progress || 0" size="small" :show-info="false" />
          <em>{{ Math.round(record?.progress || 0) }}%</em>
        </div>
      </div>
      <div class="annotation-batch-progress-block annotation-batch-progress-block-mine">
        <div class="annotation-batch-progress-meta">
          <span>我的任务进度</span>
          <strong>{{ annotationMyProgressText(record) }}</strong>
        </div>
        <div class="annotation-batch-progress-line">
          <a-progress :percent="record?.my_progress || 0" size="small" :show-info="false" />
          <em>{{ Math.round(record?.my_progress || 0) }}%</em>
        </div>
      </div>
    </button>
    <div v-else class="annotation-batch-progress-card">
      <div class="annotation-batch-progress-block">
        <div class="annotation-batch-progress-meta">
          <span>总任务进度</span>
          <em v-if="annotationReworkRoundText(record)" class="annotation-rework-round">
            {{ annotationReworkRoundText(record) }}
          </em>
          <strong>{{ annotationTotalProgressText(record) }}</strong>
        </div>
        <div class="annotation-batch-progress-line">
          <a-progress :percent="record?.progress || 0" size="small" :show-info="false" />
          <em>{{ Math.round(record?.progress || 0) }}%</em>
        </div>
      </div>
      <div class="annotation-batch-progress-block annotation-batch-progress-block-mine">
        <div class="annotation-batch-progress-meta">
          <span>我的任务进度</span>
          <strong>{{ annotationMyProgressText(record) }}</strong>
        </div>
        <div class="annotation-batch-progress-line">
          <a-progress :percent="record?.my_progress || 0" size="small" :show-info="false" />
          <em>{{ Math.round(record?.my_progress || 0) }}%</em>
        </div>
      </div>
    </div>

    <div class="annotation-batch-status-actions">
      <div class="annotation-batch-status-line">
        <span>当前状态</span>
        <strong :class="annotationStatusClass(record?.status)">{{ record?.status_label || '-' }}</strong>
      </div>
      <a-space class="annotation-action-buttons" @click.stop>
        <a-button v-if="isDetail" size="small" :icon="h(ArrowLeftOutlined)" @click="emit('back')">
          返回
        </a-button>
        <a-button v-else size="small" :icon="h(FileSearchOutlined)" @click="emitWithRecord('open-tasks')">
          任务
        </a-button>
        <a-button
          v-if="record?.status === 'unpublished' && canPublish"
          size="small"
          :disabled="isDetail"
          :icon="h(SendOutlined)"
          @click="emitWithRecord('publish')"
        >
          发布
        </a-button>
        <a-button
          v-if="
            ['in_progress', 'rejected'].includes(record?.status || '')
            && (isDetail ? (canCompleteBatch || canCompletePersonal) : canCompleteRecord)
          "
          size="small"
          :disabled="isDetail"
          :icon="h(CheckCircleOutlined)"
          @click="emitWithRecord('complete')"
        >
          完成
        </a-button>
        <a-button
          v-if="record?.status === 'annotation_completed' && canQuality"
          size="small"
          :disabled="isDetail"
          :icon="h(ExperimentOutlined)"
          @click="emitWithRecord('quality')"
        >
          质检
        </a-button>
        <a-button
          v-if="record?.status === 'quality_completed'"
          size="small"
          :icon="h(FileSearchOutlined)"
          @click="emitWithRecord('quality-detail')"
        >
          详情
        </a-button>
        <span
          v-if="!hasPrimaryAction"
          class="annotation-action-placeholder"
          aria-hidden="true"
        />
        <a-button
          v-if="canDelete"
          size="small"
          danger
          :disabled="isDetail"
          :icon="h(DeleteOutlined)"
          @click="emitWithRecord('delete')"
        >
          删除
        </a-button>
      </a-space>
    </div>
  </article>
</template>
