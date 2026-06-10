<script setup lang="ts">
import {
  DeleteOutlined,
  HolderOutlined,
  PlusOutlined,
  SaveOutlined,
} from '@ant-design/icons-vue'
import type { SelectProps } from 'ant-design-vue'
import FieldError from '../../components/form/FieldError.vue'
import type { EditableDisplayField, ProjectFormState } from './types'
import { fieldDisplayKind, fieldInfoText } from '../../utils/fieldLabels'
import type { FieldErrors } from '../../utils/formErrors'
import ProjectDataDisplayConfigSection from './ProjectDataDisplayConfigSection.vue'
import type { AnnotationConditionPayload } from '../../api/annotation'
import type { AnnotationFieldOption } from '../annotation/types'

defineProps<{
  open: boolean
  mode: 'create' | 'edit'
  submitting: boolean
  ownersLoading: boolean
  fieldsLoading: boolean
  projectForm: ProjectFormState
  fieldErrors: FieldErrors
  dataSourceSelectOptions: SelectProps['options']
  ownerSelectOptions: SelectProps['options']
  fieldSelectOptions: SelectProps['options']
  coverageFieldOptions: AnnotationFieldOption[]
  positiveResultOptions: SelectProps['options']
  draggedDisplayFieldName: string | null
  displayFieldDropTargetName: string | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  ok: []
  clearFieldError: [key: string]
  ownerChange: [ownerId: string | undefined]
  sourceChange: [sourceIdentifier: string | undefined]
  displayFieldDragStart: [event: DragEvent, field: EditableDisplayField]
  displayFieldDragOver: [event: DragEvent, field: EditableDisplayField]
  displayFieldDragLeave: [field: EditableDisplayField]
  displayFieldDrop: [event: DragEvent, field: EditableDisplayField]
  displayFieldDragEnd: []
  addAnnotation: []
  removeAnnotation: [rowId: number]
  addResult: []
  removeResult: [rowId: number]
  coverageConditionsChange: [conditions: AnnotationConditionPayload[]]
}>()
</script>

<template>
  <a-modal
    :open="open"
    :title="mode === 'create' ? '新增项目信息' : '编辑项目信息'"
    width="1040px"
    wrap-class-name="project-form-modal-wrap"
    destroy-on-close
    :footer="null"
    @update:open="emit('update:open', $event)"
  >
    <a-form class="project-config-form" layout="vertical">
      <div class="form-section">
        <div class="form-section-title">基础信息</div>
        <div class="modal-form-row two-col">
          <label class="modal-field required">
            <span>项目名称</span>
            <a-input
              v-model:value="projectForm.projectName"
              :disabled="mode === 'edit'"
              allow-clear
              show-count
              :maxlength="20"
              placeholder="全局唯一，不超过20个字符"
              :status="fieldErrors.projectName ? 'error' : undefined"
              @update:value="emit('clearFieldError', 'projectName')"
            />
            <FieldError :message="fieldErrors.projectName" />
          </label>
          <label class="modal-field required">
            <span>项目负责人</span>
            <a-select
              v-model:value="projectForm.ownerId"
              allow-clear
              show-search
              :loading="ownersLoading"
              option-filter-prop="label"
              placeholder="请选择项目负责人"
              :options="ownerSelectOptions"
              :status="fieldErrors.ownerId ? 'error' : undefined"
              @change="emit('ownerChange', $event as string | undefined)"
            />
            <FieldError :message="fieldErrors.ownerId" />
          </label>
        </div>
        <div class="modal-form-row">
          <label class="modal-field required">
            <span>项目时间范围</span>
            <a-range-picker
              v-model:value="projectForm.dateRange"
              format="YYYY-MM-DD"
              style="width: 100%"
              :placeholder="['开始日期', '结束日期']"
              :status="fieldErrors.dateRange ? 'error' : undefined"
              @change="emit('clearFieldError', 'dateRange')"
            />
            <FieldError :message="fieldErrors.dateRange" />
          </label>
        </div>
        <div class="modal-form-row">
          <label class="modal-field textarea-field">
            <span>项目描述</span>
            <a-textarea
              v-model:value="projectForm.description"
              :rows="3"
              show-count
              :maxlength="200"
              placeholder="简要描述项目内容"
            />
          </label>
        </div>
      </div>

      <div class="form-section">
        <div class="form-section-title">业务信息</div>
        <div class="modal-form-row two-col">
          <label class="modal-field required">
            <span>依赖数据源</span>
            <a-select
              v-model:value="projectForm.sourceIdentifier"
              allow-clear
              show-search
              option-filter-prop="label"
              placeholder="请选择依赖数据源"
              :options="dataSourceSelectOptions"
              :status="fieldErrors.sourceIdentifier ? 'error' : undefined"
              @change="emit('sourceChange', $event as string | undefined)"
            />
            <FieldError :message="fieldErrors.sourceIdentifier" />
          </label>
          <label class="modal-field">
            <span>数据源描述</span>
            <a-input
              v-model:value="projectForm.sourceDescription"
              allow-clear
              show-count
              :maxlength="200"
              placeholder="选填，简要说明数据源用途或范围"
            />
          </label>
        </div>

        <div v-if="!projectForm.sourceIdentifier" class="empty-config-hint compact">
          请选择依赖数据源，以配置任务列表字段与标注项。
        </div>

        <div v-else class="business-config-expanded">
          <div class="modal-form-row config-row">
            <div class="modal-field required">
              <span>任务列表字段</span>
              <div class="config-control">
                <div class="config-help">
                  勾选需展示在任务列表中的字段，并可设置列表列展示别名（留空则用默认名）。
                </div>
                <a-spin :spinning="fieldsLoading">
                  <div class="field-picker-list">
                    <div
                      v-for="field in projectForm.displayFieldRows"
                      :key="field.source_field_name"
                      class="field-picker-row"
                      :class="{
                        'is-checked': field.checked,
                        'is-dragging': draggedDisplayFieldName === field.source_field_name,
                        'is-drag-over': displayFieldDropTargetName === field.source_field_name,
                      }"
                      @dragover="emit('displayFieldDragOver', $event, field)"
                      @dragleave="emit('displayFieldDragLeave', field)"
                      @drop="emit('displayFieldDrop', $event, field)"
                    >
                      <span
                        class="field-drag-handle"
                        :draggable="field.checked"
                        title="拖动调整展示顺序"
                        @dragstart="emit('displayFieldDragStart', $event, field)"
                        @dragend="emit('displayFieldDragEnd')"
                      >
                        <HolderOutlined />
                      </span>
                      <a-checkbox
                        v-model:checked="field.checked"
                        @update:checked="emit('clearFieldError', 'displayFields')"
                      />
                      <div
                        class="field-tech-name"
                        :title="fieldInfoText(field.source_field_name, field.field_type, field.default_label)"
                      >
                        <strong>{{ field.source_field_name }}</strong>
                        <em class="field-type-pill">{{ fieldDisplayKind(field.field_type) }}</em>
                      </div>
                      <a-input
                        v-model:value="field.display_alias"
                        class="field-alias-input"
                        :disabled="!field.checked"
                        maxlength="120"
                        placeholder="列表展示名"
                      />
                    </div>
                  </div>
                </a-spin>
                <FieldError :message="fieldErrors.displayFields" />
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="projectForm.sourceIdentifier" class="form-section">
        <div class="form-section-title">标注配置</div>
        <div class="business-config-expanded">
          <div class="modal-form-row config-row">
            <div class="modal-field required">
              <span>标注项</span>
              <div class="config-control">
                <div class="config-help">
                  每项选择一个数据源字段，并填写标注弹窗内的展示名称（选填则使用字段默认名）。
                </div>
                <div class="dynamic-list">
                  <div v-for="row in projectForm.annotationRows" :key="row.row_id" class="dynamic-row">
                    <a-select
                      v-model:value="row.source_field_name"
                      class="dynamic-select"
                      allow-clear
                      show-search
                      option-filter-prop="label"
                      placeholder="数据源字段"
                      :options="fieldSelectOptions"
                      :status="fieldErrors.annotationRows ? 'error' : undefined"
                      @change="emit('clearFieldError', 'annotationRows')"
                    />
                    <a-input
                      v-model:value="row.item_alias"
                      class="dynamic-input"
                      maxlength="120"
                      placeholder="标注项展示名称（选填）"
                    />
                    <a-button
                      aria-label="删除标注项"
                      size="small"
                      type="text"
                      :disabled="projectForm.annotationRows.length <= 1"
                      @click="emit('removeAnnotation', row.row_id)"
                    >
                      <template #icon><DeleteOutlined /></template>
                    </a-button>
                  </div>
                  <a-button type="dashed" block @click="emit('addAnnotation')">
                    <template #icon><PlusOutlined /></template>
                    增加标注项
                  </a-button>
                </div>
                <FieldError :message="fieldErrors.annotationRows" />
              </div>
            </div>
          </div>

          <div class="modal-form-row config-row">
            <div class="modal-field required">
              <span>标注结果</span>
              <div class="config-control">
                <div class="dynamic-list">
                  <div v-for="row in projectForm.resultRows" :key="row.row_id" class="dynamic-row compact">
                    <a-input
                      v-model:value="row.result_name"
                      class="dynamic-input"
                      maxlength="80"
                      placeholder="标注结果"
                      :status="fieldErrors.resultRows ? 'error' : undefined"
                      @update:value="emit('clearFieldError', 'resultRows')"
                    />
                    <a-button
                      aria-label="删除标注结果"
                      size="small"
                      type="text"
                      :disabled="projectForm.resultRows.length <= 1"
                      @click="emit('removeResult', row.row_id)"
                    >
                      <template #icon><DeleteOutlined /></template>
                    </a-button>
                  </div>
                  <a-button type="dashed" block @click="emit('addResult')">
                    <template #icon><PlusOutlined /></template>
                    增加标注结果项
                  </a-button>
                </div>
                <FieldError :message="fieldErrors.resultRows" />
              </div>
            </div>
          </div>
        </div>
      </div>

      <ProjectDataDisplayConfigSection
        v-if="projectForm.sourceIdentifier"
        :project-form="projectForm"
        :field-options="coverageFieldOptions"
        :positive-result-options="positiveResultOptions"
        :error="fieldErrors.dataDisplayConfig"
        @clear-field-error="emit('clearFieldError', $event)"
        @coverage-conditions-change="emit('coverageConditionsChange', $event)"
      />
    </a-form>
    <div class="modal-footer-row">
      <a-button @click="emit('update:open', false)">取消</a-button>
      <a-button type="primary" :loading="submitting" @click="emit('ok')">
        <template #icon><SaveOutlined /></template>
        保存
      </a-button>
    </div>
  </a-modal>
</template>
