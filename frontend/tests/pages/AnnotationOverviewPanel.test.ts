import { flushPromises, mount } from '@vue/test-utils'
import { computed, defineComponent, h, inject, provide } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import AnnotationOverviewPanel from '../../src/pages/annotation/AnnotationOverviewPanel.vue'
import type { AnnotationOverview } from '../../src/api/annotation'

const chartMock = vi.hoisted(() => ({
  setOption: vi.fn(),
  resize: vi.fn(),
  dispose: vi.fn(),
}))

vi.mock('echarts/core', () => ({
  use: vi.fn(),
  init: vi.fn(() => chartMock),
}))
vi.mock('echarts/charts', () => ({ BarChart: {}, PieChart: {} }))
vi.mock('echarts/components', () => ({
  GridComponent: {},
  LegendComponent: {},
  TooltipComponent: {},
}))
vi.mock('echarts/renderers', () => ({ CanvasRenderer: {} }))

const overview: AnnotationOverview = {
  metrics: {
    total_tasks: 10,
    annotated_tasks: 8,
    annotation_completion_rate: 80,
    recognition_accuracy: 70,
    prediction_effective_rate: 90,
    model_accuracy: 60,
    rule_accuracy: 80,
  },
  my_metrics: {
    assigned_tasks: 4,
    annotated_tasks: 3,
    pending_tasks: 1,
    completion_rate: 75,
    quality_pass_rate: null,
  },
  annotated_distribution: { annotated: 8, unannotated: 2 },
  batch_rankings: [
    {
      batch_id: 8,
      batch_code: 'PRJ-20260602-0001.BATCH-20260602-0001',
      batch_name: '概览批次A',
      accuracy: 90,
      coverage: 80,
      progress: 80,
      task_total: 10,
      annotated_count: 8,
      pass_count: 9,
      group_accuracy: [{ group_value: '合同', total: 5, passed: 4, accuracy: 80 }],
    },
  ],
  group_field_name: 'pred_usage',
  group_field_label: '用途预测结果',
  group_accuracy: [{ group_value: '售后', total: 10, passed: 7, accuracy: 70 }],
  annotation_item_accuracy_by_batch: [
    {
      batch_id: 8,
      batch_code: 'PRJ-20260602-0001.BATCH-20260602-0001',
      batch_name: '概览批次A',
      items: [
        {
          item_id: 1,
          source_field_name: 'pred_scene',
          item_label: '场景预测结果',
          total: 10,
          passed: 8,
          accuracy: 80,
        },
      ],
    },
  ],
  category_accuracy: [],
  my_task_batches: [
    {
      index: 1,
      batch_id: 8,
      batch_code: 'PRJ-20260602-0001.BATCH-20260602-0001',
      batch_name: '我的概览批次',
      created_by: '管理员用户',
      created_at: '2026-06-02T09:00:00',
      assigned_count: 4,
      annotated_count: 3,
      status: 'in_progress',
      status_label: '进行中',
      completion_rate: 75,
      quality_pass_rate: null,
    },
  ],
  my_tasks: [],
}

const expandedOverview: AnnotationOverview = {
  ...overview,
  batch_rankings: Array.from({ length: 6 }, (_, index) => ({
    batch_id: index + 1,
    batch_code: `PRJ-20260602-0001.BATCH-20260602-${String(index + 1).padStart(4, '0')}`,
    batch_name: `概览批次${index + 1}`,
    accuracy: 90 - index,
    coverage: 80,
    progress: 80,
    task_total: 10,
    annotated_count: 8,
    pass_count: 9,
    group_accuracy: [{ group_value: `分组${index + 1}`, total: 10, passed: 8, accuracy: 80 }],
  })),
  group_accuracy: Array.from({ length: 6 }, (_, index) => ({
    group_value: `分组${index + 1}`,
    total: 20 - index,
    passed: 10,
    accuracy: 50 + index,
  })),
  annotation_item_accuracy_by_batch: Array.from({ length: 6 }, (_, batchIndex) => ({
    batch_id: batchIndex + 1,
    batch_code: `PRJ-20260602-0001.BATCH-20260602-${String(batchIndex + 1).padStart(4, '0')}`,
    batch_name: `概览批次${batchIndex + 1}`,
    items: Array.from({ length: 4 }, (_, itemIndex) => ({
      item_id: itemIndex + 1,
      source_field_name: `field_${itemIndex + 1}`,
      item_label: `标注项${itemIndex + 1}`,
      total: 10,
      passed: 8 - itemIndex,
      accuracy: 80 - itemIndex * 10,
    })),
  })),
}

const tableRowsKey = 'annotation-overview-test-table-rows'

const ATableStub = defineComponent({
  props: {
    dataSource: { type: Array, default: () => [] },
    scroll: { type: Object, default: () => ({}) },
  },
  setup(props, { slots }) {
    provide(tableRowsKey, computed(() => props.dataSource))
    return () =>
      h(
        'div',
        {
          class: 'table-stub',
          'data-row-count': String(props.dataSource.length),
          'data-scroll-y': String(props.scroll.y ?? ''),
        },
        slots.default?.(),
      )
  },
})

const ATableColumnStub = defineComponent({
  setup(_, { slots }) {
    const rows = inject<ReturnType<typeof computed<unknown[]>>>(tableRowsKey)
    return () => h('div', (rows?.value ?? []).flatMap((record, index) => slots.default?.({ record, index }) ?? []))
  },
})

describe('AnnotationOverviewPanel', () => {
  function mountPanel(data: AnnotationOverview = overview) {
    return mount(AnnotationOverviewPanel, {
      props: { overview: data, loading: false },
      global: {
        stubs: {
          'a-table': ATableStub,
          'a-table-column': ATableColumnStub,
          'a-modal': { template: '<section><slot /></section>' },
        },
      },
    })
  }

  it('renders dashboard metrics and opens my task batch with personal scope', async () => {
    const wrapper = mountPanel()
    await flushPromises()

    expect(wrapper.text()).toContain('大盘数据')
    expect(wrapper.text()).toContain('我的标注')
    expect(wrapper.text()).toContain('整体准确率排行榜')
    expect(wrapper.find('.table-stub').attributes('data-row-count')).toBe('6')
    expect(wrapper.find('.table-stub').attributes('data-scroll-y')).toBe('252')

    await wrapper.find('.annotation-ranking-row').trigger('click')
    expect(wrapper.text()).toContain('当前批次：概览批次A')

    await wrapper.find('.annotation-overview-batch-link').trigger('click')
    expect(wrapper.emitted('open-batch')).toEqual([[8, 'mine']])
  })

  it('keeps dashboard cards as previews and opens full ranking detail', async () => {
    const wrapper = mountPanel(expandedOverview)
    await flushPromises()

    expect(wrapper.findAll('.annotation-ranking-row')).toHaveLength(5)
    const detailButtons = wrapper
      .findAll('.annotation-overview-clear')
      .filter((button) => button.text() === '查看全部')
    expect(detailButtons).toHaveLength(3)

    await detailButtons[0].trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.annotation-ranking-row')).toHaveLength(11)
    expect(wrapper.text()).toContain('PRJ-20260602-0001.BATCH-20260602-0006')
  })
})
