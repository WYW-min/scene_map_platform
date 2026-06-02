<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons-vue'
import {
  fetchAnnotationQualityDetail,
  type AnnotationBatchListItem,
  type AnnotationQualityDetail,
} from '../../api/annotation'
import { shortBusinessCode } from '../../utils/businessCode'
import { feedback } from '../../utils/feedback'
import QualityTaskTable from './QualityTaskTable.vue'
import { useQualityFieldResize } from './useQualityFieldResize'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
}>()

const loading = ref(false)
const detail = ref<AnnotationQualityDetail | null>(null)
const {
  qualityFieldGridStyle,
  resetQualityFieldLabelWidth,
  beginQualityFieldResize,
  handleQualityFieldResizeKeydown,
} = useQualityFieldResize()

const items = computed(() => detail.value?.items ?? [])
const passRateText = computed(() => `${Number(detail.value?.quality_pass_rate ?? 0).toFixed(1)}%`)
const batchCode = computed(() => detail.value?.batch_code || props.batch?.batch_code || '-')
const reviewedText = computed(() => {
  if (!detail.value) return '-'
  return `${detail.value.reviewed_count} / ${detail.value.total}`
})
const finalResultClass = computed(() => [
  'annotation-quality-final-result',
  detail.value?.quality_result === 'rejected' ? 'is-rejected' : 'is-passed',
])

watch(
  () => [props.open, props.batch?.id],
  async () => {
    resetQualityFieldLabelWidth()
    if (!props.open || !props.batch) {
      detail.value = null
      return
    }
    loading.value = true
    try {
      detail.value = await fetchAnnotationQualityDetail(props.batch.id)
    } catch (error) {
      detail.value = null
      feedback.error(error instanceof Error ? error.message : '质检结果加载失败', { scope: 'annotation-quality-detail' })
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

function closeModal() {
  emit('update:open', false)
}

</script>

<template>
  <a-modal
    :open="open"
    title="质检结果"
    width="1120px"
    :footer="null"
    @cancel="closeModal"
  >
    <div class="annotation-quality-panel">
      <div class="annotation-quality-summary">
        <div class="annotation-quality-summary-item">
          <span>批次ID</span>
          <a-tooltip :title="batchCode" :mouse-enter-delay="0.5">
            <strong>{{ shortBusinessCode(batchCode) }}</strong>
          </a-tooltip>
        </div>
        <div class="annotation-quality-summary-item">
          <span>质检包数量</span>
          <strong>{{ detail?.total ?? 0 }} 条</strong>
        </div>
        <div class="annotation-quality-summary-item">
          <span>已质检</span>
          <strong>{{ reviewedText }}</strong>
        </div>
        <div class="annotation-quality-summary-item">
          <span>质检合格率</span>
          <strong>{{ passRateText }}</strong>
        </div>
      </div>

      <div v-if="detail" class="annotation-quality-detail-meta">
        <span :class="finalResultClass">
          <CloseCircleOutlined v-if="detail.quality_result === 'rejected'" />
          <CheckCircleOutlined v-else />
          {{ detail.quality_result_label }}
        </span>
        <span>操作人：{{ detail.operated_by || '-' }}</span>
        <span v-if="detail.remark">备注：{{ detail.remark }}</span>
      </div>

      <QualityTaskTable
        mode="detail"
        :items="items"
        :display-fields="detail?.display_fields ?? []"
        :loading="loading"
        :quality-field-grid-style="qualityFieldGridStyle"
        @field-resize-start="beginQualityFieldResize"
        @field-resize-reset="resetQualityFieldLabelWidth"
        @field-resize-keydown="handleQualityFieldResizeKeydown"
      />

      <div class="annotation-quality-footer">
        <a-button @click="closeModal">关闭</a-button>
      </div>
    </div>
  </a-modal>
</template>
