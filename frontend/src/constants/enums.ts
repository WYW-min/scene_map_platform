export const projectStatusOptions = [
  { value: 'enabled', label: '启用' },
  { value: 'disabled', label: '停用' },
] as const

export type ProjectStatus = (typeof projectStatusOptions)[number]['value']

export const projectStatusLabels: Record<ProjectStatus, string> = {
  enabled: '启用',
  disabled: '停用',
}

export const sceneAreas = ['中国大陆', '中国非大陆', '海外'] as const

export type SceneArea = (typeof sceneAreas)[number]

export const sceneCategoryStatusOptions = [
  { value: 'draft', label: '草稿' },
  { value: 'official', label: '正式' },
] as const

export type SceneCategoryStatus = (typeof sceneCategoryStatusOptions)[number]['value']

export const sceneCategoryStatusLabels: Record<SceneCategoryStatus, string> = {
  draft: '草稿',
  official: '正式',
}

export const ruleStatusOptions = [
  { value: 'unpublished', label: '未发布' },
  { value: 'active', label: '生效中' },
  { value: 'offline', label: '已下线' },
] as const

export type RuleStatus = (typeof ruleStatusOptions)[number]['value']

export const ruleTypeOptions = [
  { value: 'deterministic', label: '确定性' },
  { value: 'non_deterministic', label: '非确定性' },
] as const

export type RuleType = (typeof ruleTypeOptions)[number]['value']
