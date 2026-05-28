const FIELD_TYPE_SUFFIX_PATTERN =
  /\s*[（(]\s*(?:string|str|int|integer|bigint|smallint|tinyint|uint\d*|int\d*|float|double|decimal(?:\s*\(\s*\d+\s*,\s*\d+\s*\))?|numeric|number|date|datetime|timestamp|bool|boolean)\s*[）)]\s*$/i

export type FieldDisplayKind = 'string' | 'decimal' | 'bool' | 'date'

export function cleanFieldDisplayName(value: string | null | undefined, fallback = '') {
  const clean = String(value ?? '').trim().replace(FIELD_TYPE_SUFFIX_PATTERN, '').trim()
  return clean || fallback.trim()
}

export function fieldDisplayKind(fieldType: string | null | undefined): FieldDisplayKind {
  const clean = unwrapFieldType(String(fieldType ?? '').trim().toLowerCase())
  if (clean === 'bool' || clean === 'boolean') return 'bool'
  if (clean.includes('date') || clean.includes('time')) return 'date'
  if (
    clean === 'decimal' ||
    clean === 'integer' ||
    clean === 'bigint' ||
    clean === 'smallint' ||
    clean === 'tinyint' ||
    clean === 'double' ||
    clean === 'numeric' ||
    clean === 'number' ||
    clean.startsWith('decimal') ||
    clean.startsWith('int') ||
    clean.startsWith('uint') ||
    clean.startsWith('float')
  ) {
    return 'decimal'
  }
  return 'string'
}

export function fieldInfoText(
  sourceFieldName: string | null | undefined,
  fieldType: string | null | undefined,
  displayName?: string | null,
) {
  const sourceName = String(sourceFieldName ?? '').trim()
  const kind = fieldDisplayKind(fieldType)
  const cleanDisplayName = cleanFieldDisplayName(displayName, '')
  if (cleanDisplayName && cleanDisplayName !== sourceName) {
    return `${sourceName}（${kind}，“${cleanDisplayName}”）`
  }
  return `${sourceName}（${kind}）`
}

function unwrapFieldType(value: string) {
  let clean = value
  let changed = true
  while (changed) {
    changed = false
    for (const wrapper of ['nullable', 'lowcardinality']) {
      const prefix = `${wrapper}(`
      if (clean.startsWith(prefix) && clean.endsWith(')')) {
        clean = clean.slice(prefix.length, -1).trim()
        changed = true
        break
      }
    }
  }
  return clean
}
