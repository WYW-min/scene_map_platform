import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import { useImportWorkflow } from '../../src/components/import-workflow/useImportWorkflow'
import type { ImportCommitOutcome, ImportValidateResult } from '../../src/components/import-workflow/types'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  open: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

function makeWorkflow({
  projectId = 1,
  validateFile,
  commitImport = vi.fn(),
  onImported = vi.fn(),
  close = vi.fn(),
}: {
  projectId?: number
  validateFile: (projectId: number, file: File) => Promise<ImportValidateResult>
  commitImport?: (batchId: string, totalRows: number) => Promise<ImportCommitOutcome>
  onImported?: ReturnType<typeof vi.fn>
  close?: ReturnType<typeof vi.fn>
}) {
  return {
    workflow: useImportWorkflow({
      open: ref(true),
      projectId: ref(projectId),
      templateFileName: 'template.xlsx',
      missingProjectMessage: '请先选择当前项目',
      downloadTemplate: vi.fn(),
      validateFile,
      commitImport,
      onImported,
      close,
    }),
    commitImport,
    onImported,
    close,
  }
}

function uploadSampleFile(workflow: ReturnType<typeof useImportWorkflow>) {
  workflow.beforeUpload(new File(['sample'], 'rules.xlsx', { lastModified: 1 }))
  workflow.nextStep()
}

describe('useImportWorkflow', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('keeps validation issues typed and reuses the cached validation result for the same file', async () => {
    const validateFile = vi.fn(async () => ({
      valid: false,
      import_batch_id: null,
      errors: [{ row_number: 3, field: '规则项字段', message: '规则项字段不存在' }],
      warnings: [{ row_number: 5, field: '规则项连接关系', message: '最后一条规则项连接关系会被系统忽略' }],
      summary: { total: 5, valid: 4 },
    }))
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledOnce()
    expect(workflow.resultStatus.value).toBe('校验失败')
    expect(workflow.summary.value).toBe('共 5 行，通过 4 行')
    expect(workflow.issues.value.map((item) => item.issue_type_label)).toEqual(['错误', '警告'])

    workflow.toggleIssues()
    expect(workflow.issuesExpanded.value).toBe(false)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledOnce()
    expect(workflow.issuesExpanded.value).toBe(false)
  })

  it('moves from validated import batch to commit result and closes after completion', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 2, valid: 2 },
    }))
    const { workflow, commitImport, onImported, close } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => ({ ok: true, summary: '共 2 行，已写入 1 条规则 / 2 条规则项' })),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()

    expect(workflow.step.value).toBe(2)
    expect(workflow.commitStatus.value).toBe('待写入')
    expect(workflow.commitSummary.value).toBe('共 2 行，已写入 0 行')

    workflow.nextStep()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 2)
    expect(workflow.commitStatus.value).toBe('已写入')
    expect(workflow.commitSummary.value).toBe('共 2 行，已写入 1 条规则 / 2 条规则项')
    expect(onImported).toHaveBeenCalledOnce()

    workflow.nextStep()
    expect(close).toHaveBeenCalledOnce()
  })

  it('requires the current project before validation', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 1, valid: 1 },
    }))
    const { workflow } = makeWorkflow({ projectId: 0, validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '请先选择当前项目',
      key: 'scene-map-feedback-import-workflow-validate',
      duration: undefined,
    })
  })
})
