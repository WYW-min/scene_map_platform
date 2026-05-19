<script setup lang="ts">
import type { StandardRuleDetail, StandardRuleItem } from '../../api/standardRules'

defineProps<{
  open: boolean
  detail?: StandardRuleDetail | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
}>()

const itemColumns = [
  { title: '序号', dataIndex: 'sort_order', key: 'sort_order', width: 72 },
  { title: '字段', key: 'field', width: 180 },
  { title: '操作符', dataIndex: 'operator', key: 'operator', width: 96 },
  { title: '比较值', key: 'compare_value', width: 180 },
  { title: '权重', dataIndex: 'weight', key: 'weight', width: 72 },
  { title: '连接', dataIndex: 'logic_relation_label', key: 'logic_relation_label', width: 72 },
  { title: '备注', dataIndex: 'remark', key: 'remark' },
]

const versionColumns = [
  { title: '版本', dataIndex: 'version_label', key: 'version_label', width: 90 },
  { title: '规则项数', dataIndex: 'item_count', key: 'item_count', width: 90 },
  { title: '权重合计', dataIndex: 'weight_total', key: 'weight_total', width: 90 },
  { title: '编辑人', dataIndex: 'edited_by', key: 'edited_by', width: 120 },
  { title: '编辑时间', dataIndex: 'edited_at', key: 'edited_at', width: 150 },
  { title: '表达式', dataIndex: 'logic_expression', key: 'logic_expression' },
]

const historyColumns = [
  { title: '动作', dataIndex: 'operation_name', key: 'operation_name', width: 150 },
  { title: '操作人', dataIndex: 'actor_name', key: 'actor_name', width: 120 },
  { title: '时间', dataIndex: 'created_at', key: 'created_at', width: 160 },
]

function formatValue(record: StandardRuleItem) {
  if (record.operator === '为空') return '-'
  return record.compare_value_end
    ? `${record.compare_value} ~ ${record.compare_value_end}`
    : record.compare_value || '-'
}

function formatDateTime(value?: string | null) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}
</script>

<template>
  <a-modal
    :open="open"
    width="1080px"
    title="标准规则详情"
    wrap-class-name="rule-detail-modal-wrap"
    :footer="null"
    @update:open="emit('update:open', $event)"
  >
    <template v-if="detail">
      <div class="rule-detail-summary">
        <div>
          <span>规则名称</span>
          <strong>{{ detail.rule_name }}</strong>
        </div>
        <div>
          <span>所属项目</span>
          <strong>{{ detail.project_name }}（{{ detail.project_code }}）</strong>
        </div>
        <div>
          <span>场景分类</span>
          <strong>{{ detail.level_1_name }} / {{ detail.level_2_name }} / {{ detail.level_3_name }}</strong>
        </div>
        <div>
          <span>当前状态</span>
          <strong>{{ detail.status_label }}</strong>
        </div>
        <div>
          <span>当前版本</span>
          <strong>{{ detail.current_version_label }}</strong>
        </div>
        <div>
          <span>规则类型</span>
          <strong>{{ detail.rule_type_label }}</strong>
        </div>
      </div>

      <a-tabs class="rule-detail-tabs">
        <a-tab-pane key="items" tab="当前规则项">
          <a-table
            :columns="itemColumns"
            :data-source="detail.current_items"
            :pagination="false"
            row-key="sort_order"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'field'">
                {{ record.field_label }}（{{ record.source_field_name }}）
              </template>
              <template v-else-if="column.key === 'compare_value'">
                {{ formatValue(record) }}
              </template>
            </template>
          </a-table>
        </a-tab-pane>
        <a-tab-pane key="versions" tab="版本快照">
          <a-table
            :columns="versionColumns"
            :data-source="detail.versions"
            :pagination="false"
            row-key="id"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'edited_at'">
                {{ formatDateTime(record.edited_at) }}
              </template>
            </template>
          </a-table>
        </a-tab-pane>
        <a-tab-pane key="history" tab="操作历史">
          <a-table
            :columns="historyColumns"
            :data-source="detail.operation_history"
            :pagination="false"
            row-key="id"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'created_at'">
                {{ formatDateTime(record.created_at) }}
              </template>
            </template>
          </a-table>
        </a-tab-pane>
      </a-tabs>

      <div class="modal-footer-row">
        <a-button type="primary" @click="emit('update:open', false)">关闭</a-button>
      </div>
    </template>
  </a-modal>
</template>
