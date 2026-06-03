const BEIJING_TIME_ZONE = 'Asia/Shanghai'

function normalizeUtcInput(value: string) {
  const clean = value.trim()
  if (!clean) return ''
  if (/[zZ]$|[+-]\d{2}:?\d{2}$/.test(clean)) return clean
  return `${clean.replace(' ', 'T')}Z`
}

export function formatBeijingDateTime(value?: string | null) {
  if (!value) return '-'
  const date = new Date(normalizeUtcInput(value))
  if (Number.isNaN(date.getTime())) return value
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: BEIJING_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date)
  const byType = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${byType.year}-${byType.month}-${byType.day} ${byType.hour}:${byType.minute}`
}
