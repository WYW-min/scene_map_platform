<script setup lang="ts">
import { EditOutlined } from '@ant-design/icons-vue'
import type { ProjectDetail } from '../../api/projects'
import { formatBeijingDateTime } from '../../utils/dateTime'
import { cleanFieldDisplayName, fieldDisplayKind, fieldInfoText } from '../../utils/fieldLabels'
import { DATA_DISPLAY_MODULE_OPTIONS } from './dataDisplayConfig'

defineProps<{
  open: boolean
  loading: boolean
  detail: ProjectDetail | null
  canEditProject: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  edit: []
}>()

function getStatusColor(status: string) {
  return status === 'enabled' ? 'success' : 'error'
}

function formatDateTime(value: string) {
  return formatBeijingDateTime(value)
}

function displayFieldTitle(item: { display_alias?: string; item_alias?: string; source_field_name: string }) {
  return cleanFieldDisplayName(item.display_alias || item.item_alias, item.source_field_name)
}

function detailFieldTooltip(item: {
  display_alias?: string
  item_alias?: string
  source_field_name: string
  field_type: string
}) {
  return fieldInfoText(item.source_field_name, item.field_type, item.display_alias || item.item_alias)
}

function enabledDisplayModules(detail: ProjectDetail) {
  const labels = new Map(DATA_DISPLAY_MODULE_OPTIONS.map((item) => [item.value, item.label]))
  return (detail.data_display_config?.display_modules ?? [])
    .map((item) => labels.get(item) ?? item)
    .join('、') || '-'
}

function positiveResultNames(detail: ProjectDetail) {
  const positiveCodes = new Set(detail.data_display_config?.positive_result_codes ?? [])
  return detail.result_options
    .filter((item) => positiveCodes.has(item.result_code))
    .map((item) => item.result_name)
    .join('、') || '-'
}

function coverageConditionCount(detail: ProjectDetail) {
  return detail.data_display_config?.coverage_conditions?.length ?? 0
}
</script>

<template>
  <a-modal
    :open="open"
    title="项目详情"
    width="1320px"
    :footer="null"
    @update:open="emit('update:open', $event)"
  >
    <a-spin :spinning="loading">
      <template v-if="detail">
        <div class="project-detail-modal-content">
          <div class="project-detail-hero">
            <div class="project-detail-mark">项</div>
            <div class="project-detail-title-block">
              <div class="project-detail-title-row">
                <h2>{{ detail.project_name }}</h2>
                <a-tag :color="getStatusColor(detail.status)">{{ detail.status_label }}</a-tag>
              </div>
              <p>{{ detail.project_code }}</p>
            </div>
          </div>

          <div class="project-detail-summary">
            <div class="project-detail-summary-item">
              <span>项目负责人</span>
              <strong>{{ detail.owner_name }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>项目时间范围</span>
              <strong>{{ detail.start_date }} ~ {{ detail.end_date }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>依赖数据源</span>
              <strong>{{ detail.data_source.source_identifier }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>准确结果定义</span>
              <strong>{{ positiveResultNames(detail) }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>覆盖样本条件</span>
              <strong>{{ coverageConditionCount(detail) }} 条</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>创建人</span>
              <strong>{{ detail.created_by }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>创建时间</span>
              <strong>{{ formatDateTime(detail.created_at) }}</strong>
            </div>
            <div class="project-detail-summary-item">
              <span>最近更新</span>
              <strong>{{ detail.updated_by }} / {{ formatDateTime(detail.updated_at) }}</strong>
            </div>
          </div>

          <div class="project-detail-description-grid">
            <div class="project-detail-section">
              <div class="project-detail-section-title">项目描述</div>
              <p class="project-detail-text">{{ detail.description || '-' }}</p>
            </div>

            <div class="project-detail-section">
              <div class="project-detail-section-title">数据源描述</div>
              <p class="project-detail-text">{{ detail.data_source.description || '-' }}</p>
            </div>
            <div class="project-detail-section">
              <div class="project-detail-section-title">数据展示模块</div>
              <p class="project-detail-text">{{ enabledDisplayModules(detail) }}</p>
            </div>
          </div>

          <div class="project-detail-config-grid">
            <div class="project-detail-config-panel">
              <div class="project-detail-section-title">任务列表字段</div>
              <div class="project-detail-chip-list">
                <div
                  v-for="item in detail.display_fields"
                  :key="item.id"
                  class="project-detail-field-card"
                  :title="detailFieldTooltip(item)"
                >
                  <strong>{{ displayFieldTitle(item) }}</strong>
                  <span>
                    <code>{{ item.source_field_name }}</code>
                    <em>{{ fieldDisplayKind(item.field_type) }}</em>
                  </span>
                </div>
                <span v-if="detail.display_fields.length === 0" class="project-detail-empty">-</span>
              </div>
            </div>

            <div class="project-detail-config-panel">
              <div class="project-detail-section-title">标注配置</div>
              <div class="project-detail-annotation-grid">
                <div class="project-detail-subsection">
                  <div class="project-detail-subtitle">标注项</div>
                  <div class="project-detail-chip-list">
                    <div
                      v-for="item in detail.annotation_items"
                      :key="item.id"
                      class="project-detail-field-card"
                      :title="detailFieldTooltip(item)"
                    >
                      <strong>{{ displayFieldTitle(item) }}</strong>
                      <span>
                        <code>{{ item.source_field_name }}</code>
                        <em>{{ fieldDisplayKind(item.field_type) }}</em>
                      </span>
                    </div>
                    <span v-if="detail.annotation_items.length === 0" class="project-detail-empty">-</span>
                  </div>
                </div>

                <div class="project-detail-subsection">
                  <div class="project-detail-subtitle">标注结果</div>
                  <div class="project-detail-result-list">
                    <a-tag
                      v-for="item in detail.result_options"
                      :key="item.id"
                      class="project-detail-result"
                    >
                      {{ item.result_name }}
                    </a-tag>
                    <span v-if="detail.result_options.length === 0" class="project-detail-empty">-</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div class="project-detail-footer">
          <a-button v-if="canEditProject" type="primary" @click="emit('edit')">
            <template #icon><EditOutlined /></template>
            编辑
          </a-button>
          <a-button @click="emit('update:open', false)">关闭</a-button>
        </div>
      </template>
    </a-spin>
  </a-modal>
</template>
