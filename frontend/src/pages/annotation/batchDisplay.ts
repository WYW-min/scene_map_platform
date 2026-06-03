import type { AnnotationBatchListItem } from '../../api/annotation'
import { formatBeijingDateTime } from '../../utils/dateTime'

export function formatAnnotationDateTime(value?: string | null) {
  return formatBeijingDateTime(value)
}

export function annotationStatusClass(status?: string) {
  return `annotation-status ${status || ''}`
}

export function annotationTotalProgressText(record?: AnnotationBatchListItem | null) {
  if (!record) return '0/0'
  return `${record.annotated_count}/${record.task_total}`
}

export function annotationMyProgressText(record?: AnnotationBatchListItem | null) {
  if (!record || record.my_task_total <= 0) return '暂未分配'
  return `${record.my_annotated_count}/${record.my_task_total}`
}

export function annotationAnnotatorText(record?: AnnotationBatchListItem | null) {
  return record && record.annotator_count > 0 ? `${record.annotator_count} 人` : '-'
}

export function annotationSampleConditionText(record?: AnnotationBatchListItem | null) {
  if (!record) return '-'
  return record.sample_condition_count > 0 ? `${record.sample_condition_count} 条` : '无筛选条件'
}

export function annotationSampleTotalText(record?: AnnotationBatchListItem | null) {
  return `${record?.task_total ?? 0} 条`
}

export function annotationReworkRoundText(record?: AnnotationBatchListItem | null) {
  if (record?.status !== 'rejected') return ''
  return record.reject_count ? `返工轮次 ${record.reject_count}` : ''
}
