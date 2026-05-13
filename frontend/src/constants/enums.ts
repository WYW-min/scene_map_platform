export const projectStatusOptions = [
  { value: 'enabled', label: '启用' },
  { value: 'disabled', label: '停用' },
] as const

export type ProjectStatus = (typeof projectStatusOptions)[number]['value']

export const projectStatusLabels: Record<ProjectStatus, string> = {
  enabled: '启用',
  disabled: '停用',
}
