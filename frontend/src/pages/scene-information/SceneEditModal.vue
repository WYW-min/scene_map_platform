<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import {
  sceneAreas,
  updateSceneCategory,
  type ProjectOption,
  type SceneArea,
  type SceneCategoryItem,
} from '../../api/sceneCategories'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'

const props = defineProps<{
  open: boolean
  record: SceneCategoryItem | null
  project?: ProjectOption
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  updated: []
}>()

const editForm = reactive({
  level3Name: '',
  level3Definition: '',
  keywordsText: '',
  area: '中国大陆' as SceneArea,
  remark: '',
})

const editSubmitting = ref(false)
const { runOnce } = useActionGuard()

watch(
  () => props.record,
  (record) => {
    if (!record) return
    Object.assign(editForm, {
      level3Name: record.level_3_name,
      level3Definition: record.level_3_definition,
      keywordsText: record.keywords.join(';'),
      area: record.area,
      remark: record.remark,
    })
  },
  { immediate: true },
)

async function submitEdit() {
  await runOnce('scene-edit-submit', async () => {
    if (!props.record || editSubmitting.value) return
    if (!editForm.level3Name.trim()) {
      feedback.warning('请填写三级分类名称', { scope: 'scene-edit-submit' })
      return
    }
    if (splitKeywords(editForm.keywordsText).length === 0) {
      feedback.warning('请填写场景关键词', { scope: 'scene-edit-submit' })
      return
    }
    editSubmitting.value = true
    try {
      const resp = await updateSceneCategory(props.record.level_3_id, {
        level_3_name: editForm.level3Name,
        level_3_definition: editForm.level3Definition,
        keywords: splitKeywords(editForm.keywordsText),
        area: editForm.area,
        remark: editForm.remark,
      })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-edit-submit' })
        return
      }
      feedback.success('三级分类已更新', { scope: 'scene-edit-submit' })
      emit('update:open', false)
      emit('updated')
    } finally {
      editSubmitting.value = false
    }
  })
}

function splitKeywords(value: string): string[] {
  return value
    .replace(/，/g, ';')
    .replace(/,/g, ';')
    .split(';')
    .map((item) => item.trim())
    .filter(Boolean)
}
</script>

<template>
  <a-modal
    :open="open"
    width="900px"
    title="编辑场景分类"
    wrap-class-name="scene-edit-modal-wrap"
    :closable="!editSubmitting"
    :footer="null"
    :mask-closable="!editSubmitting"
    @update:open="emit('update:open', $event)"
  >
    <template v-if="record">
      <div class="scene-modal-scope">
        <span>
          所属项目：{{ record.project_name }}
          <em v-if="project?.project_code">（{{ project.project_code }}）</em>
        </span>
        <em>负责人：{{ record.project_owner_name }}</em>
      </div>
      <a-form layout="vertical">
        <div class="scene-edit-form-grid">
          <a-form-item label="一级分类" required>
            <div class="scene-readonly-control">{{ record.level_1_name }}</div>
          </a-form-item>
          <a-form-item label="一级分类定义" required>
            <div class="scene-readonly-control">{{ record.level_1_definition || '暂无定义' }}</div>
          </a-form-item>
          <a-form-item label="二级分类" required>
            <div class="scene-readonly-control">{{ record.level_2_name }}</div>
          </a-form-item>
          <a-form-item label="二级分类定义" required>
            <div class="scene-readonly-control">{{ record.level_2_definition || '暂无定义' }}</div>
          </a-form-item>
          <a-form-item label="三级分类名称" required>
            <a-input v-model:value="editForm.level3Name" />
          </a-form-item>
          <a-form-item label="三级分类定义">
            <a-input v-model:value="editForm.level3Definition" />
          </a-form-item>
          <a-form-item label="场景关键词" required>
            <a-input v-model:value="editForm.keywordsText" placeholder="用分号、逗号分隔" />
          </a-form-item>
          <a-form-item label="作用区域" required>
            <a-select v-model:value="editForm.area">
              <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
                {{ area }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item class="scene-modal-wide-field" label="备注">
            <a-textarea v-model:value="editForm.remark" :rows="3" />
          </a-form-item>
        </div>
      </a-form>
    </template>
    <div class="modal-footer-row">
      <a-button :disabled="editSubmitting" @click="emit('update:open', false)">取消</a-button>
      <a-button type="primary" :loading="editSubmitting" @click="submitEdit">保存</a-button>
    </div>
  </a-modal>
</template>
