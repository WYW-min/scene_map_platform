<script setup lang="ts">
import { computed } from 'vue'
import type { AnnotationCondition } from '../../api/annotation'

const maxExpressionItemsPerRow = 3

const props = withDefaults(defineProps<{
  conditions: AnnotationCondition[]
  popover?: boolean
}>(), {
  popover: false,
})

type ExpressionItem = {
  key: string
  field: string
  fieldTitle: string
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

const sortedConditions = computed(() =>
  [...props.conditions].sort((left, right) => (left.sort_order || 0) - (right.sort_order || 0)),
)

const expressionGroups = computed<ExpressionGroup[]>(() => {
  const groups: ExpressionGroup[] = [{ key: 'group-0', items: [], wrapped: false }]
  sortedConditions.value.forEach((condition, index) => {
    const field = condition.field_label || condition.source_field_name
    groups[groups.length - 1].items.push({
      key: `condition-${condition.id ?? condition.sort_order ?? index}`,
      field,
      fieldTitle:
        field === condition.source_field_name
          ? field
          : `${field}（${condition.source_field_name}）`,
      operator: condition.operator,
      value: formatExpressionValue(condition),
    })
    if (condition.logic_relation === 'or' && index < sortedConditions.value.length - 1) {
      groups.push({ key: `group-${index + 1}`, items: [], wrapped: false })
    }
  })
  const nonEmptyGroups = groups.filter((group) => group.items.length > 0)
  return nonEmptyGroups.map((group) => ({
    ...group,
    wrapped: nonEmptyGroups.length > 1 && group.items.length > 1,
  }))
})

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

function formatExpressionValue(condition: AnnotationCondition) {
  if (condition.operator === '为空' || condition.operator === '不为空') return '-'
  if (condition.filter_value_end) return `${condition.filter_value} ~ ${condition.filter_value_end}`
  if (['bool', 'boolean'].includes(condition.field_type.toLowerCase())) {
    if (condition.filter_value === 'true') return '是'
    if (condition.filter_value === 'false') return '否'
  }
  return condition.filter_value || '-'
}
</script>

<template>
  <div
    class="annotation-condition-expression"
    :class="{ 'annotation-condition-expression-popover-content': popover }"
  >
    <template v-if="popover">
      <span>完整表达式</span>
    </template>
    <div v-if="expressionGroups.length" class="annotation-condition-expression-line">
      <template v-for="(group, groupIndex) in expressionGroups" :key="group.key">
        <span v-if="groupIndex > 0" class="annotation-condition-expression-connector">或</span>
        <span class="annotation-condition-expression-group" :class="{ wrapped: group.wrapped }">
          <span class="annotation-condition-expression-group-body">
            <template v-for="(row, rowIndex) in expressionRows(group.items)" :key="row.key">
              <span class="annotation-condition-expression-row">
                <span v-if="group.wrapped && rowIndex === 0" class="annotation-condition-expression-paren">(</span>
                <template v-for="(item, itemIndex) in row.items" :key="item.key">
                  <span
                    v-if="row.startIndex + itemIndex > 0"
                    class="annotation-condition-expression-connector and"
                  >
                    且
                  </span>
                  <span class="annotation-condition-expression-item">
                    <span class="annotation-condition-expression-field" :title="item.fieldTitle">
                      {{ item.field }}
                    </span>
                    <span class="annotation-condition-expression-operator">{{ item.operator }}</span>
                    <span class="annotation-condition-expression-value">{{ item.value }}</span>
                  </span>
                </template>
                <span
                  v-if="group.wrapped && rowIndex === expressionRows(group.items).length - 1"
                  class="annotation-condition-expression-paren"
                >
                  )
                </span>
              </span>
            </template>
          </span>
        </span>
      </template>
    </div>
    <span v-else class="annotation-condition-expression-empty">无筛选条件</span>
  </div>
</template>
