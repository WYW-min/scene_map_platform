import type { AnnotationBatchStatus } from '../../api/annotation'

export type AnnotationFieldOption = {
  source_field_name: string
  field_type: string
  label: string
  title: string
}

export type TargetUserOption = {
  user_id: string
  display_name: string
}

export type AnnotationBatchFilters = {
  status?: AnnotationBatchStatus
  createdBy?: string
  updatedBy?: string
  keyword?: string
}
