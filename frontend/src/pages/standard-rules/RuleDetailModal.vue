<script setup lang="ts">
import { computed, ref } from 'vue'
import { DownOutlined, UpOutlined } from '@ant-design/icons-vue'
import type {
  StandardRuleDetail,
  StandardRuleItem,
  StandardRuleOperationHistory,
} from '../../api/standardRules'

const props = defineProps<{
  open: boolean
  detail?: StandardRuleDetail | null
  canEdit?: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  edit: []
}>()

const itemColumns = [
  { title: '序号', dataIndex: 'sort_order', key: 'sort_order', width: 72, align: 'center' },
  { title: '字段', key: 'field', width: 150, align: 'center' },
  { title: '操作符', dataIndex: 'operator', key: 'operator', width: 96, align: 'center' },
  { title: '比较值', key: 'compare_value', width: 180, align: 'center' },
  { title: '权重', key: 'weight', width: 72, align: 'center' },
  { title: '连接', dataIndex: 'logic_relation_label', key: 'logic_relation_label', width: 72, align: 'center' },
]

const versionColumns = [
  { title: '版本', dataIndex: 'version_label', key: 'version_label', width: 90, align: 'center' },
  { title: '规则项数', dataIndex: 'item_count', key: 'item_count', width: 90, align: 'center' },
  { title: '权重合计', key: 'weight_total', width: 90, align: 'center' },
  { title: '编辑人', dataIndex: 'edited_by', key: 'edited_by', width: 120, align: 'center' },
  { title: '编辑时间', dataIndex: 'edited_at', key: 'edited_at', width: 150, align: 'center' },
  { title: '表达式', key: 'logic_expression', align: 'center' },
]

const historyColumns = [
  { title: '动作', key: 'operation_name', width: 150, align: 'center' },
  { title: '操作人', dataIndex: 'actor_name', key: 'actor_name', width: 120, align: 'center' },
  { title: '时间', dataIndex: 'created_at', key: 'created_at', width: 160, align: 'center' },
]

const itemPagination = { pageSize: 8, showSizeChanger: false, hideOnSinglePage: true }
const versionPagination = { pageSize: 5, showSizeChanger: false, hideOnSinglePage: true }
const historyPagination = { pageSize: 8, showSizeChanger: false, hideOnSinglePage: true }
const historyPageSize = historyPagination.pageSize
const tableScroll = { y: 300 }
const maxExpressionItemsPerRow = 3
const activeVersionExpressionPopoverKey = ref<string | null>(null)
const referenceExpanded = ref(false)

let versionExpressionPointerState: {
  pointerId: number
  startX: number
  startY: number
  startHeight: number
  moved: boolean
} | null = null
let suppressVersionExpressionPopoverOpen = false

type ExpressionItem = {
  key: string
  field: string
  operator: string
  value: string
}

type ExpressionGroup = {
  key: string
  items: ExpressionItem[]
  wrapped: boolean
}

type ExpressionRow = {
  key: string
  items: ExpressionItem[]
  startIndex: number
}

type ExpressionTerm = ExpressionItem & {
  connector: '' | '且' | '或'
  openParen: boolean
  closeParen: boolean
}

type ExpressionTermRow = {
  key: string
  terms: ExpressionTerm[]
  startIndex: number
}

type HistoryTableRow = StandardRuleOperationHistory & {
  __placeholder?: boolean
}

const paddedOperationHistory = computed<HistoryTableRow[]>(() => {
  const rows = props.detail?.operation_history ?? []
  if (!rows.length) return []
  const remainder = rows.length % historyPageSize
  if (remainder === 0) return rows
  const placeholderCount = historyPageSize - remainder
  return [
    ...rows,
    ...Array.from({ length: placeholderCount }, (_, index) => ({
      id: -index - 1,
      operation_code: '',
      operation_name: '',
      operation_type: '',
      actor_id: '',
      actor_name: '',
      created_at: '',
      __placeholder: true,
    })),
  ]
})

function formatValue(record: StandardRuleItem) {
  if (record.operator === '为空' || record.operator === '不为空') return '-'
  if (record.field_type.toLowerCase() === 'bool' || record.field_type.toLowerCase() === 'boolean') {
    if (record.compare_value === 'true') return '是'
    if (record.compare_value === 'false') return '否'
  }
  return record.compare_value_end
    ? `${record.compare_value} ~ ${record.compare_value_end}`
    : record.compare_value || '-'
}

function fieldTooltip(record: StandardRuleItem) {
  const fieldLabel = record.field_label || record.source_field_name
  return fieldLabel === record.source_field_name
    ? fieldLabel
    : `${fieldLabel}（${record.source_field_name}）`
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

function formatOperationName(value?: string | null) {
  if (!value) return '-'
  return value.replace(/标准规则/g, '').trim() || value
}

function historyRowClassName(record: HistoryTableRow) {
  return record.__placeholder ? 'rule-history-placeholder-row' : ''
}

function ruleItemSummary(detail: StandardRuleDetail) {
  return `${detail.current_items.length} 项，权重合计 ${detail.weight_total}%`
}

function expressionGroups(items: StandardRuleItem[]): ExpressionGroup[] {
  const groups: ExpressionGroup[] = [{ key: 'group-0', items: [], wrapped: false }]
  items.forEach((item, index) => {
    groups[groups.length - 1].items.push({
      key: `item-${item.sort_order || index}`,
      field: item.field_label || item.source_field_name,
      operator: item.operator,
      value: formatExpressionValue(item),
    })
    if (item.logic_relation_label === '或') {
      groups.push({ key: `group-${index + 1}`, items: [], wrapped: false })
    }
  })
  const nonEmptyGroups = groups.filter((group) => group.items.length > 0)
  return nonEmptyGroups.map((group) => {
    return {
      ...group,
      wrapped: nonEmptyGroups.length > 1 && group.items.length > 1,
    }
  })
}

function expressionRows(items: ExpressionItem[]): ExpressionRow[] {
  if (!items.length) return []
  const rowCount = Math.ceil(items.length / maxExpressionItemsPerRow)
  const baseCount = Math.floor(items.length / rowCount)
  const extraCount = items.length % rowCount
  const rows: ExpressionRow[] = []
  let startIndex = 0
  for (let rowIndex = 0; rowIndex < rowCount; rowIndex += 1) {
    const count = baseCount + (rowIndex < extraCount ? 1 : 0)
    rows.push({
      key: `row-${rowIndex}`,
      items: items.slice(startIndex, startIndex + count),
      startIndex,
    })
    startIndex += count
  }
  return rows
}

function expressionTerms(items: StandardRuleItem[]): ExpressionTerm[] {
  return expressionGroups(items).flatMap((group, groupIndex) =>
    group.items.map((item, itemIndex) => ({
      ...item,
      connector: groupIndex === 0 && itemIndex === 0 ? '' : itemIndex === 0 ? '或' : '且',
      openParen: group.wrapped && itemIndex === 0,
      closeParen: group.wrapped && itemIndex === group.items.length - 1,
    })),
  )
}

function expressionTermRows(items: StandardRuleItem[]): ExpressionTermRow[] {
  const terms = expressionTerms(items)
  if (!terms.length) return []
  const rowCount = Math.ceil(terms.length / maxExpressionItemsPerRow)
  const baseCount = Math.floor(terms.length / rowCount)
  const extraCount = terms.length % rowCount
  const rows: ExpressionTermRow[] = []
  let startIndex = 0
  for (let rowIndex = 0; rowIndex < rowCount; rowIndex += 1) {
    const count = baseCount + (rowIndex < extraCount ? 1 : 0)
    rows.push({
      key: `term-row-${rowIndex}`,
      terms: terms.slice(startIndex, startIndex + count),
      startIndex,
    })
    startIndex += count
  }
  return rows
}

function formatExpressionValue(item: StandardRuleItem) {
  if (item.operator === '为空' || item.operator === '不为空') return '-'
  if (item.compare_value_end) return `${item.compare_value} ~ ${item.compare_value_end}`
  if (['bool', 'boolean'].includes(item.field_type.toLowerCase())) {
    if (item.compare_value === 'true') return '是'
    if (item.compare_value === 'false') return '否'
  }
  return item.compare_value || '-'
}

function expressionText(items: StandardRuleItem[]) {
  const groups = expressionGroups(items)
  if (!groups.length) return '暂无逻辑表达式'
  return groups
    .map((group) => {
      const text = group.items
        .map((item) => `${item.field} ${item.operator} ${item.value}`)
        .join(' 且 ')
      return group.wrapped ? `(${text})` : text
    })
    .join(' 或 ')
}

function versionExpressionText(record: { items?: StandardRuleItem[]; logic_expression?: string | null }) {
  return record.items?.length ? expressionText(record.items) : record.logic_expression || '暂无逻辑表达式'
}

function versionExpressionKey(record: { id?: number; version_no?: number; version_label?: string }) {
  return String(record.id ?? record.version_no ?? record.version_label ?? '')
}

function beginVersionExpressionResizePointer(event: PointerEvent) {
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture?.(event.pointerId)
  versionExpressionPointerState = {
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    startHeight: target.offsetHeight,
    moved: false,
  }
}

function trackVersionExpressionResizePointer(event: PointerEvent) {
  if (!versionExpressionPointerState || versionExpressionPointerState.pointerId !== event.pointerId) return
  const deltaX = Math.abs(event.clientX - versionExpressionPointerState.startX)
  const deltaY = Math.abs(event.clientY - versionExpressionPointerState.startY)
  if (deltaX > 3 || deltaY > 3) versionExpressionPointerState.moved = true
}

function endVersionExpressionResizePointer(event: PointerEvent) {
  if (!versionExpressionPointerState || versionExpressionPointerState.pointerId !== event.pointerId) return
  const target = event.currentTarget as HTMLElement
  const resized =
    versionExpressionPointerState.moved ||
    Math.abs(target.offsetHeight - versionExpressionPointerState.startHeight) > 1
  target.releasePointerCapture?.(event.pointerId)
  versionExpressionPointerState = null
  if (!resized) return
  suppressVersionExpressionPopoverOpen = true
  window.setTimeout(() => {
    suppressVersionExpressionPopoverOpen = false
  }, 180)
}

function handleVersionExpressionPopoverOpenChange(
  record: { id?: number; version_no?: number; version_label?: string },
  nextOpen: boolean,
) {
  if (nextOpen && suppressVersionExpressionPopoverOpen) {
    activeVersionExpressionPopoverKey.value = null
    return
  }
  activeVersionExpressionPopoverKey.value = nextOpen ? versionExpressionKey(record) : null
}

function resetVersionExpressionHeights() {
  activeVersionExpressionPopoverKey.value = null
  document
    .querySelectorAll<HTMLElement>('.rule-version-expression-resize')
    .forEach((resizeArea) => resizeArea.style.removeProperty('height'))
}

function resetTabState() {
  resetVersionExpressionHeights()
}

function toggleReferenceExpanded() {
  referenceExpanded.value = !referenceExpanded.value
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
          <span>规则编号</span>
          <strong>{{ detail.rule_code || detail.id }}</strong>
        </div>
        <div>
          <span>场景分类</span>
          <strong>{{ detail.level_1_name }} / {{ detail.level_2_name }} / {{ detail.level_3_name }}</strong>
        </div>
        <div>
          <span>当前状态</span>
          <strong :class="`rule-status-badge ${detail.status}`">{{ detail.status_label }}</strong>
        </div>
        <div>
          <span>当前版本</span>
          <strong>{{ detail.current_version_label }} · 共 {{ detail.version_count || 1 }} 版</strong>
        </div>
        <div>
          <span>规则类型</span>
          <strong>{{ detail.rule_type_label }}</strong>
        </div>
      </div>

      <div
        v-if="detail.reference_text"
        class="rule-detail-reference"
        :class="{ expanded: referenceExpanded }"
      >
        <div class="rule-detail-reference-head">
          <span>备注</span>
          <button
            type="button"
            :title="referenceExpanded ? '收起备注' : '展开备注'"
            @click="toggleReferenceExpanded"
          >
            <UpOutlined v-if="referenceExpanded" />
            <DownOutlined v-else />
          </button>
        </div>
        <p>{{ detail.reference_text }}</p>
      </div>

      <a-tabs class="rule-detail-tabs" @change="resetTabState" @tabClick="resetTabState">
        <a-tab-pane key="items" tab="当前版本">
          <div class="rule-detail-tab-summary">
            <div class="rule-detail-summary-field">
              <span>总览</span>
              <strong>{{ ruleItemSummary(detail) }}</strong>
            </div>
            <div class="rule-detail-expression-field">
              <span>完整表达式</span>
              <div class="rule-expression-line" aria-label="完整规则项表达式">
                <template v-if="detail.current_items.length">
                  <template v-for="row in expressionTermRows(detail.current_items)" :key="row.key">
                    <span class="rule-expression-row">
                      <template v-for="term in row.terms" :key="term.key">
                        <span
                          v-if="term.connector"
                          class="rule-expression-connector"
                          :class="{ and: term.connector === '且' }"
                        >
                          {{ term.connector }}
                        </span>
                        <span v-if="term.openParen" class="rule-expression-paren">(</span>
                        <span class="rule-expression-item">
                          <span class="rule-expression-field">{{ term.field }}</span>
                          <span class="rule-expression-operator">{{ term.operator }}</span>
                          <span class="rule-expression-value">{{ term.value }}</span>
                        </span>
                        <span v-if="term.closeParen" class="rule-expression-paren">)</span>
                      </template>
                    </span>
                  </template>
                </template>
                <span v-else class="rule-expression-empty">暂无逻辑表达式</span>
              </div>
            </div>
          </div>
          <a-table
            :columns="itemColumns"
            :data-source="detail.current_items"
            :pagination="itemPagination"
            :scroll="tableScroll"
            row-key="sort_order"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'field'">
                <a-tooltip :title="fieldTooltip(record)">
                  <span class="rule-detail-field-name">{{ record.field_label || record.source_field_name }}</span>
                </a-tooltip>
              </template>
              <template v-else-if="column.key === 'compare_value'">
                {{ formatValue(record) }}
              </template>
              <template v-else-if="column.key === 'weight'">
                {{ record.weight }}%
              </template>
            </template>
          </a-table>
        </a-tab-pane>
        <a-tab-pane key="versions" tab="版本快照">
          <div class="rule-version-panel">
            <div class="rule-version-table-area">
              <a-table
                :columns="versionColumns"
                :data-source="detail.versions"
                :pagination="versionPagination"
                row-key="id"
                size="small"
              >
                <template #bodyCell="{ column, record }">
                  <template v-if="column.key === 'edited_at'">
                    {{ formatDateTime(record.edited_at) }}
                  </template>
                  <template v-else-if="column.key === 'weight_total'">
                    {{ record.weight_total }}%
                  </template>
                  <template v-else-if="column.key === 'logic_expression'">
                    <a-popover
                      trigger="click"
                      placement="topLeft"
                      overlay-class-name="rule-expression-popover"
                      :open="activeVersionExpressionPopoverKey === versionExpressionKey(record)"
                      @openChange="(open: boolean) => handleVersionExpressionPopoverOpenChange(record, open)"
                    >
                      <template #content>
                        <div class="rule-expression-popover-content">
                          <span>完整表达式</span>
                          <strong>{{ versionExpressionText(record) }}</strong>
                        </div>
                      </template>
                      <div
                        class="rule-version-expression-resize"
                        @pointerdown="beginVersionExpressionResizePointer"
                        @pointermove="trackVersionExpressionResizePointer"
                        @pointerup="endVersionExpressionResizePointer"
                        @pointercancel="endVersionExpressionResizePointer"
                      >
                        <div class="rule-expression-line compact" aria-label="版本规则项表达式">
                          <template v-for="(group, groupIndex) in expressionGroups(record.items || [])" :key="group.key">
                            <span v-if="groupIndex > 0" class="rule-expression-connector">或</span>
                            <span class="rule-expression-group" :class="{ wrapped: group.wrapped }">
                              <span class="rule-expression-group-body">
                                <template v-for="(row, rowIndex) in expressionRows(group.items)" :key="row.key">
                                  <span class="rule-expression-row">
                                    <span v-if="group.wrapped && rowIndex === 0" class="rule-expression-paren">(</span>
                                    <template v-for="(item, itemIndex) in row.items" :key="item.key">
                                      <span v-if="row.startIndex + itemIndex > 0" class="rule-expression-connector and">
                                        且
                                      </span>
                                      <span class="rule-expression-item">
                                        <span class="rule-expression-field">{{ item.field }}</span>
                                        <span class="rule-expression-operator">{{ item.operator }}</span>
                                        <span class="rule-expression-value">{{ item.value }}</span>
                                      </span>
                                      <span
                                        v-if="
                                          group.wrapped &&
                                          row.startIndex + itemIndex === group.items.length - 1
                                        "
                                        class="rule-expression-paren"
                                      >
                                        )
                                      </span>
                                    </template>
                                  </span>
                                </template>
                              </span>
                            </span>
                          </template>
                        </div>
                      </div>
                    </a-popover>
                  </template>
                </template>
              </a-table>
            </div>
          </div>
        </a-tab-pane>
        <a-tab-pane key="history" tab="操作历史">
          <a-table
            :columns="historyColumns"
            :data-source="paddedOperationHistory"
            :pagination="historyPagination"
            :scroll="tableScroll"
            :row-class-name="historyRowClassName"
            row-key="id"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="record.__placeholder">
                <span aria-hidden="true">&nbsp;</span>
              </template>
              <template v-else-if="column.key === 'operation_name'">
                {{ formatOperationName(record.operation_name) }}
              </template>
              <template v-else-if="column.key === 'created_at'">
                {{ formatDateTime(record.created_at) }}
              </template>
            </template>
          </a-table>
        </a-tab-pane>
      </a-tabs>

      <div class="modal-footer-row">
        <a-button v-if="canEdit" @click="emit('edit')">编辑</a-button>
        <a-button type="primary" @click="emit('update:open', false)">关闭</a-button>
      </div>
    </template>
  </a-modal>
</template>
