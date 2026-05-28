import { describe, expect, it } from 'vitest'
import {
  fieldTooltipText,
  normalizeAnnotationFieldKind,
  operatorsForFieldKind,
  validateAnnotationCondition,
} from '../../src/pages/annotation/conditionContract'
import type { AnnotationConditionPayload } from '../../src/api/annotation'
import type { AnnotationFieldOption } from '../../src/pages/annotation/types'

function condition(patch: Partial<AnnotationConditionPayload>): AnnotationConditionPayload {
  return {
    source_field_name: 'amount',
    field_type: 'decimal',
    operator: '介于',
    filter_value: '1',
    filter_value_end: '9',
    logic_relation: 'and',
    sort_order: 1,
    ...patch,
  }
}

describe('annotation condition contract', () => {
  it('normalizes source field types into four annotation kinds', () => {
    expect(normalizeAnnotationFieldKind('Nullable(DateTime)')).toBe('date')
    expect(normalizeAnnotationFieldKind('Decimal(10,2)')).toBe('decimal')
    expect(normalizeAnnotationFieldKind('Boolean')).toBe('bool')
    expect(normalizeAnnotationFieldKind('LowCardinality(String)')).toBe('string')
  })

  it('limits operators by normalized field kind', () => {
    expect(operatorsForFieldKind('date')).toEqual([
      '等于',
      '不等于',
      '大于',
      '大于等于',
      '小于',
      '小于等于',
      '介于',
      '不介于',
      '为空',
      '不为空',
    ])
    expect(operatorsForFieldKind('bool')).toEqual(['等于', '不等于', '为空', '不为空'])
    expect(operatorsForFieldKind('string')).toContain('包含')
    expect(operatorsForFieldKind('decimal')).toContain('等于')
    expect(operatorsForFieldKind('decimal')).toContain('不介于')
  })

  it('validates operand boundaries with precise row message', () => {
    const field: AnnotationFieldOption = {
      source_field_name: 'amount',
      field_type: 'decimal',
      label: '订单金额',
      title: '订单金额（amount，decimal）',
    }

    expect(validateAnnotationCondition(condition({ filter_value: '10' }), 1, field)).toBe(
      '第 2 条筛选条件：数值区间下限不能大于上限',
    )
  })

  it('keeps blank string matching under empty operator instead of equals', () => {
    const field: AnnotationFieldOption = {
      source_field_name: 'industry_name',
      field_type: 'string',
      label: '行业预测',
      title: '行业预测（industry_name，string）',
    }

    expect(
      validateAnnotationCondition(
        condition({
          source_field_name: 'industry_name',
          field_type: 'string',
          operator: '为空',
          filter_value: '',
          filter_value_end: '',
        }),
        0,
        field,
      ),
    ).toBe('')
    expect(
      validateAnnotationCondition(
        condition({
          source_field_name: 'industry_name',
          field_type: 'string',
          operator: '等于',
          filter_value: '',
          filter_value_end: '',
        }),
        0,
        field,
      ),
    ).toBe('第 1 条筛选条件：筛选值不能为空')
  })

  it('accepts not empty as value-free operator for every field kind', () => {
    const fields: AnnotationFieldOption[] = [
      { source_field_name: 'industry_name', field_type: 'string', label: '行业预测', title: '' },
      { source_field_name: 'amount', field_type: 'decimal', label: '金额', title: '' },
      { source_field_name: 'created_at', field_type: 'date', label: '创建日期', title: '' },
      { source_field_name: 'enabled', field_type: 'bool', label: '是否启用', title: '' },
    ]

    fields.forEach((field) => {
      expect(
        validateAnnotationCondition(
          condition({
            source_field_name: field.source_field_name,
            field_type: field.field_type,
            operator: '不为空',
            filter_value: '',
            filter_value_end: '',
          }),
          0,
          field,
        ),
      ).toBe('')
    })
    expect(
      validateAnnotationCondition(
        condition({
          source_field_name: 'industry_name',
          field_type: 'string',
          operator: '不为空',
          filter_value: '物流',
          filter_value_end: '',
        }),
        0,
        fields[0],
      ),
    ).toBe('第 1 条筛选条件：不为空操作符不允许填写筛选值')
  })

  it('uses display label, source field name and normalized type in tooltip', () => {
    expect(
      fieldTooltipText({
        source_field_name: 'created_at',
        field_type: 'DateTime',
        label: '创建时间',
        title: '',
      }),
    ).toBe('创建时间（created_at，date）')
  })
})
