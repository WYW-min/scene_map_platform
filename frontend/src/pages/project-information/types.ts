import type { Dayjs } from 'dayjs'
import type { DataSourceField } from '../../api/projects'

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
  sourceType: string
  sourceName: string
  sourceTable?: string
  sourceDescription: string
  overviewGroupFieldName: string
  displayFieldRows: EditableDisplayField[]
  annotationRows: EditableAnnotationRow[]
  resultRows: EditableResultRow[]
}
