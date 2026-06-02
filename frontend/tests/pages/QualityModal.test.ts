import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import QualityModal from '../../src/pages/annotation/QualityModal.vue'
import type { AnnotationBatchListItem } from '../../src/api/annotation'

const generateAnnotationQualityPackageMock = vi.hoisted(() => vi.fn())
const saveAnnotationQualityMock = vi.hoisted(() => vi.fn())
const rejectAnnotationQualityMock = vi.hoisted(() => vi.fn())

vi.mock('../../src/api/annotation', () => ({
  countAnnotationQualityPackage: vi.fn(),
  generateAnnotationQualityPackage: generateAnnotationQualityPackageMock,
  saveAnnotationQuality: saveAnnotationQualityMock,
  rejectAnnotationQuality: rejectAnnotationQualityMock,
}))

vi.mock('../../src/utils/feedback', () => ({
  feedback: {
    success: vi.fn(),
    warning: vi.fn(),
    error: vi.fn(),
  },
}))

const batch: AnnotationBatchListItem = {
  id: 8,
  batch_code: 'PRJ-20260522-0055.BATCH-20260528-0001',
  batch_name: '质检批次',
  project_id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  description: '',
  status: 'annotation_completed',
  status_label: '标注完成',
  task_total: 10,
  annotated_count: 10,
  progress: 100,
  my_task_total: 0,
  my_annotated_count: 0,
  my_progress: 0,
  annotator_count: 1,
  sample_condition_count: 0,
  sample_conditions: [],
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-28T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-28T10:00:00',
  published_at: null,
  completed_at: null,
  quality_completed_at: null,
  closed_at: null,
}

const qualityPackage = {
  batch_id: batch.id,
  batch_code: batch.batch_code,
  batch_status: 'annotation_completed',
  display_fields: [],
  items: [],
  total: 0,
  quality_pass_rate: 0,
}

const stubs = {
  ConditionEditor: { template: '<div />' },
  OverflowTooltip: { props: ['content'], template: '<span>{{ content }}</span>' },
  DownOutlined: { template: '<span />' },
  'a-modal': {
    props: ['open'],
    template: '<div v-if="open"><slot /></div>',
  },
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\', $event)"><slot /></button>',
  },
  'a-input-number': {
    template: '<input />',
  },
  'a-textarea': {
    template: '<textarea />',
  },
  'a-table': {
    template: '<div><slot /></div>',
  },
  'a-table-column': {
    template: '<div />',
  },
  'a-tooltip': {
    template: '<span><slot /></span>',
  },
  'a-radio-group': {
    template: '<div><slot /></div>',
  },
  'a-radio': {
    template: '<label><slot /></label>',
  },
}

function mountModal() {
  return mount(QualityModal, {
    props: {
      open: true,
      batch,
      fields: [],
    },
    global: { stubs },
  })
}

async function generatePackage(wrapper: ReturnType<typeof mountModal>) {
  await wrapper.findAll('button').find((button) => button.text().includes('生成质检包'))?.trigger('click')
  await flushPromises()
}

describe('QualityModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    generateAnnotationQualityPackageMock.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: qualityPackage,
    })
    saveAnnotationQualityMock.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { status: 'quality_completed', status_label: '质检完成' },
    })
    rejectAnnotationQualityMock.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { status: 'rejected', status_label: '已打回' },
    })
  })

  it('allows quality pass without reviewing package items', async () => {
    const wrapper = mountModal()

    await generatePackage(wrapper)
    await wrapper.findAll('button').find((button) => button.text().includes('质检通过'))?.trigger('click')
    await flushPromises()

    expect(saveAnnotationQualityMock).toHaveBeenCalledWith(batch.id, '', [])
    expect(wrapper.emitted('changed')?.[0]).toEqual([batch.id])
  })

  it('allows quality reject without marking package items as failed', async () => {
    const wrapper = mountModal()

    await generatePackage(wrapper)
    await wrapper.findAll('button').find((button) => button.text().includes('打回'))?.trigger('click')
    await flushPromises()

    expect(rejectAnnotationQualityMock).toHaveBeenCalledWith(batch.id, '', [])
    expect(wrapper.emitted('changed')?.[0]).toEqual([batch.id])
  })
})
