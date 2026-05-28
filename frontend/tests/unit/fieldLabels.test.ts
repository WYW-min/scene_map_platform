import { describe, expect, it } from 'vitest'
import { cleanFieldDisplayName, fieldDisplayKind, fieldInfoText } from '../../src/utils/fieldLabels'

describe('field label helpers', () => {
  it('removes trailing data type suffixes from display names', () => {
    expect(cleanFieldDisplayName('主键id(int)', 'id')).toBe('主键id')
    expect(cleanFieldDisplayName('申请时间（datetime）', 'created_at')).toBe('申请时间')
    expect(cleanFieldDisplayName('订单金额(decimal(10,2))', 'amount')).toBe('订单金额')
  })

  it('keeps non-type business suffixes and falls back to source field name', () => {
    expect(cleanFieldDisplayName('时长(ms)', 'duration_ms')).toBe('时长(ms)')
    expect(cleanFieldDisplayName('', 'source_field')).toBe('source_field')
  })

  it('normalizes source field types into display kinds and tooltip text', () => {
    expect(fieldDisplayKind('Nullable(DateTime)')).toBe('date')
    expect(fieldDisplayKind('Decimal(10,2)')).toBe('decimal')
    expect(fieldDisplayKind('Boolean')).toBe('bool')
    expect(fieldInfoText('created_at', 'DateTime', '申请时间(datetime)')).toBe('created_at（date，“申请时间”）')
  })
})
