<script setup lang="ts">
import { computed, h, reactive, ref, watch } from 'vue'
import { CheckOutlined, ExperimentOutlined, RollbackOutlined } from '@ant-design/icons-vue'
import {
  generateAnnotationQualityPackage,
  rejectAnnotationQuality,
  saveAnnotationQuality,
  type AnnotationBatchListItem,
  type AnnotationConditionPayload,
  type AnnotationTaskListItem,
} from '../../api/annotation'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import ConditionEditor from './ConditionEditor.vue'
import type { AnnotationFieldOption } from './types'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  fields: AnnotationFieldOption[]
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  changed: []
}>()

const loading = ref(false)
const submitting = ref(false)
const packageItems = ref<AnnotationTaskListItem[]>([])
const { runOnce } = useActionGuard()
const form = reactive({
  count: 10,
  rejectReason: '',
  conditions: [] as AnnotationConditionPayload[],
})

const columns = computed(() => [
  { title: '序号', dataIndex: 'row_index', width: 72 },
  { title: '当前处理人', dataIndex: 'current_handler', width: 120 },
  { title: '任务状态', dataIndex: 'status_label', width: 100 },
  { title: '预测方式', dataIndex: 'prediction_method', width: 100 },
  { title: '预测结果', dataIndex: 'prediction_result' },
])

watch(
  () => props.open,
  (open) => {
    if (open) resetForm()
  },
)

function resetForm() {
  form.count = 10
  form.rejectReason = ''
  form.conditions = []
  packageItems.value = []
}

async function generatePackage() {
  await runOnce(`annotation-quality-package-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    loading.value = true
    try {
      const resp = await generateAnnotationQualityPackage(props.batch.id, {
        count: form.count,
        conditions: form.conditions,
      })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      packageItems.value = resp.data.items
      feedback.success(`已生成 ${resp.data.total} 条质检任务`, { scope: 'annotation-quality' })
    } finally {
      loading.value = false
    }
  })
}

async function passQuality() {
  await runOnce(`annotation-quality-pass-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    submitting.value = true
    try {
      const resp = await saveAnnotationQuality(props.batch.id)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      feedback.success('质检已通过', { scope: 'annotation-quality' })
      emit('update:open', false)
      emit('changed')
    } finally {
      submitting.value = false
    }
  })
}

async function rejectQuality() {
  await runOnce(`annotation-quality-reject-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    submitting.value = true
    try {
      const resp = await rejectAnnotationQuality(props.batch.id, form.rejectReason)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      feedback.success('批次已打回', { scope: 'annotation-quality' })
      emit('update:open', false)
      emit('changed')
    } finally {
      submitting.value = false
    }
  })
}
</script>

<template>
  <a-modal
    :open="open"
    title="标注质检"
    width="840px"
    :footer="null"
    @cancel="emit('update:open', false)"
  >
    <div class="annotation-quality-panel">
      <div class="annotation-form-grid">
        <label>
          <span>抽样条数</span>
          <a-input-number v-model:value="form.count" :min="1" :max="1000" />
        </label>
      </div>
      <ConditionEditor
        :conditions="form.conditions"
        :fields="fields"
        @update:conditions="(value) => (form.conditions = value)"
      />
      <div class="annotation-quality-actions">
        <a-button :loading="loading" :icon="h(ExperimentOutlined)" @click="generatePackage">生成质检包</a-button>
      </div>
      <a-table
        class="scene-data-table"
        size="small"
        row-key="id"
        :columns="columns"
        :data-source="packageItems"
        :loading="loading"
        :pagination="false"
      />
      <label class="annotation-quality-reason">
        <span>打回原因</span>
        <a-textarea v-model:value="form.rejectReason" :rows="2" placeholder="请输入质检打回原因" />
      </label>
      <div class="annotation-quality-footer">
        <a-button @click="emit('update:open', false)">取消</a-button>
        <a-button danger :loading="submitting" :icon="h(RollbackOutlined)" @click="rejectQuality">打回</a-button>
        <a-button type="primary" :loading="submitting" :icon="h(CheckOutlined)" @click="passQuality">质检通过</a-button>
      </div>
    </div>
  </a-modal>
</template>
