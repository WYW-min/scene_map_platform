<script setup lang="ts">
import type { CSSProperties } from 'vue'
import type { AnnotationQualityItem } from '../../api/annotation'
import OverflowTooltip from '../../components/OverflowTooltip.vue'
import { shortBusinessCode } from '../../utils/businessCode'
import { cleanFieldDisplayName } from '../../utils/fieldLabels'

type QualityDecision = 'pass' | 'fail'
type DisplayField = {
  source_field_name: string
  display_alias: string
}

const props = withDefaults(defineProps<{
  items: AnnotationQualityItem[]
  displayFields: DisplayField[]
  loading?: boolean
  mode?: 'review' | 'detail'
  decisions?: Record<number, QualityDecision | undefined>
  qualityFieldGridStyle?: CSSProperties
}>(), {
  loading: false,
  mode: 'detail',
  decisions: () => ({}),
  qualityFieldGridStyle: () => ({}),
})

const emit = defineEmits<{
  (event: 'decision-change', taskId: number, decision: QualityDecision): void
  (event: 'field-resize-start', value: PointerEvent): void
  (event: 'field-resize-reset'): void
  (event: 'field-resize-keydown', value: KeyboardEvent): void
}>()

function valueText(value: unknown) {
  if (value === null || value === undefined || value === '') return '-'
  return String(value)
}

function shortTaskCode(value: string) {
  return shortBusinessCode(value).replace(/\./g, '.\u200b').replace(/-/g, '-\u200b')
}

function decisionClass(decision?: string) {
  return `annotation-quality-result-badge ${decision || 'pending'}`
}

function handleDecisionChange(taskId: number, value: unknown) {
  if (value === 'pass' || value === 'fail') emit('decision-change', taskId, value)
}
</script>

<template>
  <a-table
    class="scene-data-table annotation-quality-table"
    size="small"
    row-key="id"
    :data-source="items"
    :loading="loading"
    :pagination="false"
    :scroll="{ x: 968, y: 420 }"
  >
    <a-table-column
      title="序号"
      data-index="row_index"
      :width="56"
      align="center"
      class-name="annotation-quality-index-cell"
    />
    <a-table-column
      title="任务ID"
      data-index="task_code"
      :width="140"
      align="center"
      class-name="annotation-quality-task-cell"
    >
      <template #default="{ record }">
        <a-tooltip :title="record.task_code" :mouse-enter-delay="0.5">
          <span class="annotation-quality-task-code">{{ shortTaskCode(record.task_code) }}</span>
        </a-tooltip>
      </template>
    </a-table-column>
    <a-table-column title="展示信息" :width="440" class-name="annotation-quality-sample-cell">
      <template #default="{ record }">
        <div class="annotation-quality-sample-grid annotation-quality-cell-panel" :style="qualityFieldGridStyle">
          <div
            v-for="field in displayFields"
            :key="field.source_field_name"
            class="annotation-quality-field"
          >
            <OverflowTooltip
              :content="cleanFieldDisplayName(field.display_alias, field.source_field_name)"
              :title="field.source_field_name"
              text-class="annotation-quality-overflow-label"
            />
            <button
              type="button"
              class="annotation-quality-field-resizer"
              aria-label="调整展示字段名与字段值宽度"
              @pointerdown="(event) => emit('field-resize-start', event)"
              @dblclick="emit('field-resize-reset')"
              @keydown="(event) => emit('field-resize-keydown', event)"
            />
            <OverflowTooltip
              as="strong"
              :content="valueText(record.sample_snapshot[field.source_field_name])"
              text-class="annotation-quality-overflow-text"
            />
          </div>
        </div>
      </template>
    </a-table-column>
    <a-table-column title="标注结果" :width="220" class-name="annotation-quality-result-cell">
      <template #default="{ record }">
        <div class="annotation-quality-result-panel annotation-quality-cell-panel">
          <div v-if="record.annotation_results.length" class="annotation-quality-result-list">
            <div v-for="result in record.annotation_results" :key="result.id" class="annotation-quality-result">
              <OverflowTooltip
                :content="result.annotation_item_label || '标注项'"
                text-class="annotation-quality-overflow-label"
              />
              <OverflowTooltip
                as="strong"
                :content="result.result_name"
                text-class="annotation-quality-overflow-text"
              />
            </div>
          </div>
          <span v-else class="annotation-quality-empty">-</span>
        </div>
      </template>
    </a-table-column>
    <a-table-column
      :title="mode === 'review' ? '质检操作' : '质检结果'"
      :width="112"
      align="center"
      fixed="right"
      class-name="annotation-quality-decision-cell"
    >
      <template #default="{ record }">
        <a-radio-group
          v-if="mode === 'review'"
          :value="decisions[record.id]"
          class="annotation-quality-decision"
          @update:value="(value: unknown) => handleDecisionChange(record.id, value)"
        >
          <a-radio value="pass">通过</a-radio>
          <a-radio value="fail">不通过</a-radio>
        </a-radio-group>
        <span v-else :class="decisionClass(record.quality_decision)">
          {{ record.quality_decision_label || '待定' }}
        </span>
      </template>
    </a-table-column>
  </a-table>
</template>
