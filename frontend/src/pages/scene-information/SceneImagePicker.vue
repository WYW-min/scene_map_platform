<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  DeleteOutlined,
  EyeOutlined,
  FileImageOutlined,
  PlusOutlined,
} from '@ant-design/icons-vue'
import type { SceneImageDraft } from '../../api/files'
import { feedback } from '../../utils/feedback'
import { validateSceneImageFile } from './imageValidation'

const props = defineProps<{
  images: SceneImageDraft[]
  disabled?: boolean
}>()

const emit = defineEmits<{
  'update:images': [value: SceneImageDraft[]]
}>()

const MAX_IMAGE_COUNT = 5

const localObjectUrls = new Set<string>()
const previewImage = ref<SceneImageDraft | null>(null)
const previewOpen = ref(false)
const unavailableFileCodes = ref(new Set<string>())

const previewTitle = computed(() => previewImage.value?.original_filename?.trim() || '')

const canUpload = computed(
  () => !props.disabled && props.images.length < MAX_IMAGE_COUNT,
)

watch(
  () => props.images.map((item) => ({ fileCode: item.file_code, url: item.url })),
  (activeItems) => {
    const activeUrls = new Set(activeItems.map((item) => item.url))
    const activeFileCodes = new Set(activeItems.map((item) => item.fileCode))
    Array.from(localObjectUrls).forEach((url) => {
      if (!activeUrls.has(url)) revokeLocalUrl(url)
    })
    unavailableFileCodes.value = new Set(
      Array.from(unavailableFileCodes.value).filter((fileCode) => activeFileCodes.has(fileCode)),
    )
  },
)

onBeforeUnmount(() => {
  Array.from(localObjectUrls).forEach((url) => revokeLocalUrl(url))
})

async function beforeUpload(file: File) {
  if (!canUpload.value) return false
  const validation = await validateSceneImageFile(file)
  if (!validation.valid) {
    feedback.warning(validation.message, { scope: 'scene-image-upload' })
    return false
  }
  const url = URL.createObjectURL(file)
  localObjectUrls.add(url)
  emit('update:images', [
    ...props.images,
    {
      file_code: `LOCAL-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      url,
      original_filename: file.name,
      content_type: validation.contentType,
      file_size_bytes: file.size,
      is_local: true,
      local_file: file,
    },
  ])
  feedback.success('图片已添加', { scope: 'scene-image-upload' })
  return false
}

function removeImage(fileCode: string) {
  if (props.disabled) return
  const removed = props.images.find((item) => item.file_code === fileCode)
  if (removed?.is_local) revokeLocalUrl(removed.url)
  emit(
    'update:images',
    props.images.filter((item) => item.file_code !== fileCode),
  )
}

function openPreview(image: SceneImageDraft) {
  previewImage.value = image
  previewOpen.value = true
}

function markUnavailable(image: SceneImageDraft) {
  if (image.is_local) return
  unavailableFileCodes.value = new Set([...unavailableFileCodes.value, image.file_code])
}

function isUnavailable(image: SceneImageDraft) {
  return unavailableFileCodes.value.has(image.file_code)
}

function revokeLocalUrl(url: string) {
  if (!localObjectUrls.has(url)) return
  URL.revokeObjectURL(url)
  localObjectUrls.delete(url)
}

function formatSize(size: number) {
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)}M`
  if (size >= 1024) return `${Math.max(1, Math.round(size / 1024))}K`
  return `${size}B`
}
</script>

<template>
  <div class="scene-image-picker">
    <div class="scene-image-list">
      <div v-for="image in images" :key="image.file_code" class="scene-image-tile">
        <div v-if="isUnavailable(image)" class="scene-image-unavailable">
          <FileImageOutlined />
          <span>图片不可访问</span>
        </div>
        <img
          v-else
          :src="image.url"
          :alt="image.original_filename"
          @error="markUnavailable(image)"
        />
        <div class="scene-image-mask">
          <a-tooltip title="预览">
            <button type="button" class="scene-image-icon-button" @click="openPreview(image)">
              <EyeOutlined />
            </button>
          </a-tooltip>
          <a-tooltip title="删除">
            <button
              type="button"
              class="scene-image-icon-button danger"
              :disabled="disabled"
              @click="removeImage(image.file_code)"
            >
              <DeleteOutlined />
            </button>
          </a-tooltip>
        </div>
        <div class="scene-image-meta">
          <span :title="image.original_filename">{{ image.original_filename }}</span>
          <em>{{ formatSize(image.file_size_bytes) }}</em>
        </div>
      </div>
      <a-upload
        v-if="images.length < MAX_IMAGE_COUNT"
        accept=".jpg,.jpeg,.png,image/jpeg,image/png"
        :before-upload="beforeUpload"
        :disabled="!canUpload"
        :show-upload-list="false"
      >
        <button type="button" class="scene-image-upload-tile" :disabled="!canUpload">
          <PlusOutlined />
          <span>添加图片</span>
        </button>
      </a-upload>
    </div>
    <div class="scene-image-hint">
      最多 5 张，仅支持 jpg、png，单张不超过 10M
    </div>
    <a-modal
      v-model:open="previewOpen"
      width="720px"
      :footer="null"
      class="scene-image-preview-modal"
    >
      <template #title>
        <div class="scene-image-preview-title">
          <span>图片预览</span>
          <em v-if="previewTitle" :title="previewTitle">{{ previewTitle }}</em>
        </div>
      </template>
      <div
        v-if="previewImage && isUnavailable(previewImage)"
        class="scene-image-preview-unavailable"
      >
        <FileImageOutlined />
        <span>图片暂不可访问，请联系管理员</span>
      </div>
      <img
        v-else-if="previewImage"
        class="scene-image-preview"
        :src="previewImage.url"
        :alt="previewImage.original_filename"
        @error="markUnavailable(previewImage)"
      />
    </a-modal>
  </div>
</template>
