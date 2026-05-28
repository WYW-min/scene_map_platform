export function shortBusinessCode(value: string | null | undefined) {
  const clean = String(value || '').trim()
  if (!clean) return '-'
  const parts = clean.split('.').filter(Boolean)
  return parts.at(-1) || clean
}
