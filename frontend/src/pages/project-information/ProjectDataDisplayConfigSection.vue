<script setup lang="ts">
import type { SelectProps } from 'ant-design-vue'
import type { AnnotationConditionPayload } from '../../api/annotation'
import FieldError from '../../components/form/FieldError.vue'
import ConditionEditor from '../annotation/ConditionEditor.vue'
import type { AnnotationFieldOption } from '../annotation/types'
import { DATA_DISPLAY_MODULE_OPTIONS } from './dataDisplayConfig'
import type { ProjectFormState } from './types'

defineProps<{
  projectForm: ProjectFormState
  fieldOptions: AnnotationFieldOption[]
  positiveResultOptions: SelectProps['options']
  error?: string
}>()

const emit = defineEmits<{
  clearFieldError: [key: string]
  coverageConditionsChange: [conditions: AnnotationConditionPayload[]]
}>()

function isAccuracyResultError(message?: string) {
  return Boolean(message && message.includes('准确结果定义'))
}
</script>

<template>
  <div class="form-section project-data-display-section">
    <div class="form-section-title">数据展示配置</div>

    <div class="project-display-config-groups">
      <section class="project-display-config-group">
        <div class="project-display-config-group-title">
          <strong>指标展示</strong>
          <span>选择数据概览页展示的指标卡片。</span>
        </div>
        <div class="modal-form-row">
          <label class="modal-field">
            <span>展示模块</span>
            <a-checkbox-group
              v-model:value="projectForm.dataDisplayModules"
              class="project-display-module-checks"
              :options="DATA_DISPLAY_MODULE_OPTIONS"
              @change="emit('clearFieldError', 'dataDisplayConfig')"
            />
          </label>
        </div>
      </section>

      <section class="project-display-config-group">
        <div class="project-display-config-group-title">
          <strong>指标口径</strong>
          <span>配置准确率与覆盖率的计算口径。</span>
        </div>
        <div class="modal-form-row">
          <label class="modal-field required">
            <span>准确结果定义</span>
            <div class="config-control">
              <a-select
                v-model:value="projectForm.positiveResultCodes"
                class="project-accuracy-result-select"
                mode="multiple"
                show-arrow
                allow-clear
                option-filter-prop="label"
                placeholder="请选择视为准确的标注结果"
                :options="positiveResultOptions"
                :status="isAccuracyResultError(error) ? 'error' : undefined"
                @change="emit('clearFieldError', 'dataDisplayConfig')"
              />
              <div class="config-help compact-help">用于计算各批次识别准确率。</div>
              <FieldError v-if="isAccuracyResultError(error)" :message="error" />
            </div>
          </label>
        </div>

        <div class="modal-form-row config-row">
          <div class="modal-field">
            <span>覆盖样本条件</span>
            <div class="config-control">
              <div class="config-help">
                用于计算各批次标注完成度中的批次覆盖率；字段范围限定为任务列表展示字段。
              </div>
              <ConditionEditor
                :conditions="projectForm.coverageConditions"
                :fields="fieldOptions"
                empty-text="未设置覆盖样本条件，批次覆盖率显示为 NA。"
                @update:conditions="emit('coverageConditionsChange', $event)"
              />
              <FieldError v-if="error && !isAccuracyResultError(error)" :message="error" />
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
