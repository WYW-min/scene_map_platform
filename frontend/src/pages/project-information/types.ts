import type { Dayjs } from 'dayjs'
import type { DataSourceField } from '../../api/projects'
import type { AnnotationConditionPayload } from '../../api/annotation'

export type EditableDisplayField = DataSourceField & {
  checked: boolean
  display_alias: string
}

export type EditableAnnotationRow = {
  row_id: number
  source_field_name?: string
  item_alias: string
}

export type EditableResultRow = {
  row_id: number
  result_name: string
  result_code?: string
}

export type ProjectFormState = {
  projectName: string
  ownerId: string
  ownerName: string
  dateRange: [Dayjs, Dayjs] | null
  description: string
  sourceConnectionCode: string
  sourceName: string
  sourceIdentifier?: string
  sourceDescription: string
  dataDisplayModules: string[]
  positiveResultCodes: string[]
  coverageConditions: AnnotationConditionPayload[]
  displayFieldRows: EditableDisplayField[]
  annotationRows: EditableAnnotationRow[]
  resultRows: EditableResultRow[]
}
