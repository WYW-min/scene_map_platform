<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { saveAnnotationTask, type AnnotationTaskDetail } from '../../api/annotation'
import { shortBusinessCode } from '../../utils/businessCode'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'

const props = defineProps<{
  open: boolean
  task?: AnnotationTaskDetail | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  saved: [detail: AnnotationTaskDetail]
}>()

const submitting = ref(false)
const { runOnce } = useActionGuard()
const resultByItemId = reactive<Record<number, number | undefined>>({})
const title = computed(() => (props.task ? `标注任务 ${shortBusinessCode(props.task.task_code)}` : '标注任务'))

watch(
  () => [props.open, props.task?.id],
  () => {
    if (props.open) resetForm()
  },
)

function resetForm() {
  Object.keys(resultByItemId).forEach((key) => delete resultByItemId[Number(key)])
  props.task?.annotation_items.forEach((item) => {
    const current = props.task?.current_results.find((result) => result.annotation_item_id === item.id)
    resultByItemId[item.id] = current?.result_option_id
  })
}

async function submit() {
  await runOnce(`annotation-task-save-${props.task?.id ?? 'empty'}`, async () => {
    if (!props.task) return
    const missing = props.task.annotation_items.some((item) => !resultByItemId[item.id])
    if (missing) {
      feedback.warning('请补全标注结果', { scope: 'annotation-task-save' })
      return
    }
    submitting.value = true
    try {
      const resp = await saveAnnotationTask(props.task.id, {
        task_version: props.task.task_version,
        results: props.task.annotation_items.map((item) => ({
          annotation_item_id: item.id,
          result_option_id: resultByItemId[item.id]!,
          remark: '',
        })),
      })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-task-save' })
        return
      }
      feedback.success('标注结果已保存', { scope: 'annotation-task-save' })
      emit('update:open', false)
      emit('saved', resp.data)
    } finally {
      submitting.value = false
    }
  })
}

function valueText(value: unknown) {
  if (value === null || value === undefined || value === '') return '-'
  return String(value)
}
</script>

<template>
  <a-drawer
    :open="open"
    :title="title"
    width="520px"
    class="annotation-task-annotation-drawer"
    @close="emit('update:open', false)"
  >
    <div v-if="task" class="annotation-task-modal">
      <div class="annotation-result-list">
        <section v-for="item in task.annotation_items" :key="item.id" class="annotation-result-card">
          <div class="annotation-result-card-head">
            <strong>{{ item.item_alias }}</strong>
          </div>
          <div class="annotation-result-sample-value">
            {{ valueText(task.sample_snapshot[item.source_field_name]) }}
          </div>
          <a-radio-group v-model:value="resultByItemId[item.id]" class="annotation-result-radio-group">
            <a-radio v-for="option in task.result_options" :key="option.id" :value="option.id">
              {{ option.result_name }}
            </a-radio>
          </a-radio-group>
        </section>
      </div>
    </div>
    <template #footer>
      <div class="annotation-drawer-footer">
        <a-button @click="emit('update:open', false)">取消</a-button>
        <a-button type="primary" :loading="submitting" @click="submit">保存</a-button>
      </div>
    </template>
  </a-drawer>
</template>
