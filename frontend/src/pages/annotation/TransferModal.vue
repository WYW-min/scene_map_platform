<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import {
  transferAnnotationTask,
  transferAnnotationTasks,
  type AnnotationBatchListItem,
  type AnnotationTaskListItem,
} from '../../api/annotation'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import type { TargetUserOption } from './types'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  task?: AnnotationTaskListItem | null
  selectedTasks: AnnotationTaskListItem[]
  users: TargetUserOption[]
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  transferred: []
}>()

const submitting = ref(false)
const { runOnce } = useActionGuard()
const form = reactive({
  targetUserId: '',
  targetUserName: '',
})
const mode = computed(() => (props.task ? 'single' : 'batch'))
const title = computed(() => (mode.value === 'single' ? '转交任务' : `批量转交 ${props.selectedTasks.length} 条任务`))

watch(
  () => props.open,
  (open) => {
    if (open) {
      const first = props.users[0]
      form.targetUserId = first?.user_id ?? ''
      form.targetUserName = first?.display_name ?? ''
    }
  },
)

function handleUserChange(value: unknown) {
  const userId = String(value)
  const user = props.users.find((item) => item.user_id === userId)
  form.targetUserId = userId
  form.targetUserName = user?.display_name ?? userId
}

async function submit() {
  await runOnce('annotation-transfer-submit', async () => {
    if (!form.targetUserId || !form.targetUserName) {
      feedback.warning('请选择转交人', { scope: 'annotation-transfer' })
      return
    }
    if (mode.value === 'batch' && (!props.batch || props.selectedTasks.length === 0)) {
      feedback.warning('请选择需要转交的任务', { scope: 'annotation-transfer' })
      return
    }
    submitting.value = true
    try {
      const resp = props.task
        ? await transferAnnotationTask(props.task.id, {
            task_version: props.task.task_version,
            target_user_id: form.targetUserId,
            target_user_name: form.targetUserName,
          })
        : await transferAnnotationTasks(props.batch!.id, {
            target_user_id: form.targetUserId,
            target_user_name: form.targetUserName,
            tasks: props.selectedTasks.map((task) => ({
              task_id: task.id,
              task_version: task.task_version,
            })),
          })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-transfer' })
        return
      }
      feedback.success('任务已转交', { scope: 'annotation-transfer' })
      emit('update:open', false)
      emit('transferred')
    } finally {
      submitting.value = false
    }
  })
}
</script>

<template>
  <a-modal
    :open="open"
    :title="title"
    :confirm-loading="submitting"
    ok-text="确认转交"
    cancel-text="取消"
    @ok="submit"
    @cancel="emit('update:open', false)"
  >
    <label class="annotation-transfer-field">
      <span>目标处理人</span>
      <a-select
        :value="form.targetUserId"
        show-search
        option-filter-prop="children"
        placeholder="请选择目标处理人"
        @change="handleUserChange"
      >
        <a-select-option v-for="user in users" :key="user.user_id" :value="user.user_id">
          {{ user.display_name }}
        </a-select-option>
      </a-select>
    </label>
  </a-modal>
</template>
