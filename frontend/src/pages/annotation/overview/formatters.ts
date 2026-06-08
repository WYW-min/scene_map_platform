export function formatCount(value: number | null | undefined) {
  return Number(value || 0).toLocaleString()
}

export function formatPercent(value: number | null | undefined) {
  return `${Number(value || 0)}%`
}

export function nullablePercent(value: number | null | undefined) {
  return value === null || value === undefined ? 'NA' : formatPercent(value)
}

export function formatPercentValue(value: number | null | undefined) {
  return `${Number(value || 0)
    .toFixed(1)
    .replace(/\.0$/, '')}%`
}

export function percentRate(numerator: number, denominator: number) {
  if (denominator <= 0) return 0
  return Math.round((numerator / denominator) * 10000) / 100
}

export function shortBatchCode(value: string) {
  const batchIndex = value.indexOf('.BATCH-')
  if (batchIndex >= 0) return value.slice(batchIndex + '.BATCH-'.length)
  if (value.startsWith('BATCH-')) return value.slice('BATCH-'.length)
  return value
}

export function annotationItemToneClass(index: number) {
  return `annotation-item-meter-tone-${(index % 3) + 1}`
}
