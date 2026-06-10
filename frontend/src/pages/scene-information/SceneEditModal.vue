<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import {
  sceneAreas,
  updateSceneCategory,
  type ProjectOption,
  type SceneArea,
  type SceneCategoryItem,
  type SceneCategoryUpdatePayload,
} from '../../api/sceneCategories'
import type { SceneImageDraft } from '../../api/files'
import ValidatedFormItem from '../../components/form/ValidatedFormItem.vue'
import SceneImagePicker from './SceneImagePicker.vue'
import { feedback } from '../../utils/feedback'
import {
  clearFieldError,
  clearFieldErrors,
  createFieldErrors,
  FORM_ERROR_SUMMARY,
  hasFieldErrors,
  replaceFieldErrors,
  type FieldErrors,
} from '../../utils/formErrors'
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
const editImages = ref<SceneImageDraft[]>([])
const initialEditSnapshot = ref('')
const { runOnce } = useActionGuard()
const fieldErrors = createFieldErrors()
const NAME_MAX_LENGTH = 80
const TEXT_MAX_LENGTH = 500

watch(
  () => [props.open, props.record] as const,
  ([open, record]) => {
    if (!open || !record) return
    resetEditForm(record)
  },
  { immediate: true },
)

function resetEditForm(record: SceneCategoryItem) {
  clearFieldErrors(fieldErrors)
  Object.assign(editForm, {
    level3Name: record.level_3_name,
    level3Definition: record.level_3_definition,
    keywordsText: record.keywords.join(';'),
    area: record.area,
    remark: record.remark,
  })
  editImages.value = [...(record.images || [])]
  initialEditSnapshot.value = serializeScenePayload(sceneRecordToPayload(record))
}

function handleEditImagesChange(nextImages: SceneImageDraft[]) {
  editImages.value = nextImages
}

function closeEditModal() {
  emit('update:open', false)
}

function handleEditOpenChange(open: boolean) {
  if (!open) {
    closeEditModal()
    return
  }
  emit('update:open', open)
}

async function submitEdit() {
  await runOnce('scene-edit-submit', async () => {
    if (!props.record || editSubmitting.value) return
    const errors: FieldErrors = {}
    if (!editForm.level3Name.trim()) {
      errors.level3Name = '请填写三级分类名称'
    }
    if (!editForm.level3Definition.trim()) {
      errors.level3Definition = '请填写三级分类定义'
    }
    if (splitKeywords(editForm.keywordsText).length === 0) {
      errors.keywordsText = '请填写场景关键词'
    }
    if (hasFieldErrors(errors)) {
      replaceFieldErrors(fieldErrors, errors)
      feedback.warning(FORM_ERROR_SUMMARY, { scope: 'scene-edit-submit' })
      return
    }
    clearFieldErrors(fieldErrors)
    const payload = buildSceneUpdatePayload()
    const imageFiles = localImageFiles(editImages.value)
    if (imageFiles.length === 0 && initialEditSnapshot.value === serializeScenePayload(payload)) {
      feedback.info('未检测到变更', { scope: 'scene-edit-submit' })
      return
    }
    editSubmitting.value = true
    try {
      const resp = await updateSceneCategory(
        props.record.level_3_id,
        payload,
        imageFiles,
      )
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-edit-submit' })
        return
      }
      feedback.success('三级分类已更新', { scope: 'scene-edit-submit' })
      closeEditModal()
      emit('updated')
    } finally {
      editSubmitting.value = false
    }
  })
}

function buildSceneUpdatePayload(): SceneCategoryUpdatePayload {
  return {
    level_3_name: editForm.level3Name.trim(),
    level_3_definition: editForm.level3Definition.trim(),
    keywords: splitKeywords(editForm.keywordsText),
    area: editForm.area,
    remark: editForm.remark.trim(),
    image_file_codes: savedImageCodes(editImages.value),
  }
}

function sceneRecordToPayload(record: SceneCategoryItem): SceneCategoryUpdatePayload {
  return {
    level_3_name: record.level_3_name,
    level_3_definition: record.level_3_definition,
    keywords: record.keywords,
    area: record.area,
    remark: record.remark,
    image_file_codes: (record.images || []).map((item) => item.file_code),
  }
}

function serializeScenePayload(payload: SceneCategoryUpdatePayload) {
  return JSON.stringify({
    level_3_name: payload.level_3_name.trim(),
    level_3_definition: payload.level_3_definition.trim(),
    keywords: payload.keywords.map((item) => item.trim()).filter(Boolean),
    area: payload.area,
    remark: payload.remark.trim(),
    image_file_codes: payload.image_file_codes || [],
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

function savedImageCodes(images: SceneImageDraft[]) {
  return images.filter((item) => !item.is_local).map((item) => item.file_code)
}

function localImageFiles(images: SceneImageDraft[]) {
  return images
    .map((item) => item.local_file)
    .filter((file): file is File => file instanceof File)
}
</script>

<template>
  <a-modal
    :open="open"
    width="900px"
    title="编辑场景分类"
    wrap-class-name="scene-edit-modal-wrap"
    destroy-on-close
    :closable="!editSubmitting"
    :footer="null"
    :mask-closable="!editSubmitting"
    @update:open="handleEditOpenChange"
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
          <ValidatedFormItem label="三级分类名称" required :error="fieldErrors.level3Name">
            <a-input
              v-model:value="editForm.level3Name"
              show-count
              :maxlength="NAME_MAX_LENGTH"
              @update:value="clearFieldError(fieldErrors, 'level3Name')"
            />
          </ValidatedFormItem>
          <ValidatedFormItem label="三级分类定义" required :error="fieldErrors.level3Definition">
            <a-input
              v-model:value="editForm.level3Definition"
              show-count
              :maxlength="TEXT_MAX_LENGTH"
              @update:value="clearFieldError(fieldErrors, 'level3Definition')"
            />
          </ValidatedFormItem>
          <ValidatedFormItem label="场景关键词" required :error="fieldErrors.keywordsText">
            <a-input
              v-model:value="editForm.keywordsText"
              show-count
              :maxlength="TEXT_MAX_LENGTH"
              placeholder="用分号、逗号分隔"
              @update:value="clearFieldError(fieldErrors, 'keywordsText')"
            />
          </ValidatedFormItem>
          <a-form-item label="作用区域" required>
            <a-select v-model:value="editForm.area">
              <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
                {{ area }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item class="scene-modal-wide-field" label="备注">
            <a-textarea v-model:value="editForm.remark" :rows="3" show-count :maxlength="TEXT_MAX_LENGTH" />
          </a-form-item>
          <a-form-item class="scene-modal-wide-field" label="场景图片">
            <SceneImagePicker
              :images="editImages"
              :disabled="editSubmitting"
              @update:images="handleEditImagesChange"
            />
          </a-form-item>
        </div>
      </a-form>
    </template>
    <div class="modal-footer-row">
      <a-button
        :disabled="editSubmitting"
        @click="closeEditModal"
      >
        取消
      </a-button>
      <a-button
        type="primary"
        :loading="editSubmitting"
        @click="submitEdit"
      >
        保存
      </a-button>
    </div>
  </a-modal>
</template>
