import { describe, expect, it } from 'vitest'
import { formatBeijingDateTime } from '../../src/utils/dateTime'

describe('date time formatter', () => {
  it('treats timezone-less backend timestamps as UTC and displays Beijing time', () => {
    expect(formatBeijingDateTime('2026-05-18T10:00:00')).toBe('2026-05-18 18:00')
  })

  it('keeps invalid values readable', () => {
    expect(formatBeijingDateTime('not-a-date')).toBe('not-a-date')
  })
})
