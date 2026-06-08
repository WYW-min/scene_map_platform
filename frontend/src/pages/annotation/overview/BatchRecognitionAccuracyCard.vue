<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, type GridComponentOption, type TooltipComponentOption } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { BarSeriesOption } from 'echarts/charts'
import type { ComposeOption, ECharts } from 'echarts/core'
import { formatCount, formatPercent, percentRate } from './formatters'

type RecognitionAccuracyRow = {
  batch_id: number
  batch_code: string
  batch_name: string
  task_total: number
  annotated_count: number
  pass_count: number
  accuracy: number
  completion_rate?: number
}

type ChartOption = ComposeOption<GridComponentOption | TooltipComponentOption | BarSeriesOption>

const RECOGNITION_PREVIEW_LIMIT = 8

echarts.use([BarChart, GridComponent, TooltipComponent, CanvasRenderer])

const props = defineProps<{
  rows: RecognitionAccuracyRow[]
}>()

const emit = defineEmits<{
  'show-detail': []
}>()

const recognitionRef = ref<HTMLDivElement | null>(null)
let recognitionChart: ECharts | null = null
let recognitionResizeObserver: ResizeObserver | null = null

const recognitionChartRows = computed(() => props.rows.slice(0, RECOGNITION_PREVIEW_LIMIT))
const recognitionXAxisGridStyle = computed(() => ({
  gridTemplateColumns: `repeat(${Math.max(recognitionChartRows.value.length, 1)}, minmax(0, 1fr))`,
}))
const hasRecognitionDetail = computed(() => props.rows.length > 0)
const recognitionSummary = computed(() => {
  const total = props.rows.reduce((sum, item) => sum + item.task_total, 0)
  const passed = props.rows.reduce((sum, item) => sum + item.pass_count, 0)
  const best = props.rows.reduce<RecognitionAccuracyRow | null>(
    (current, item) => (!current || item.accuracy > current.accuracy ? item : current),
    null,
  )
  return {
    average: percentRate(passed, total),
    best,
    total,
  }
})

onMounted(() => {
  renderRecognitionChart()
  initRecognitionResizeObserver()
  window.addEventListener('resize', resizeChart)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  recognitionResizeObserver?.disconnect()
  recognitionChart?.dispose()
})

watch(
  () => props.rows,
  () => {
    void renderRecognitionChart()
  },
  { deep: true },
)

async function renderRecognitionChart() {
  await nextTick()
  if (!recognitionRef.value) return
  recognitionChart ??= echarts.init(recognitionRef.value)
  recognitionChart.setOption(recognitionOption(), true)
  recognitionChart.resize()
  void initRecognitionResizeObserver()
}

async function initRecognitionResizeObserver() {
  await nextTick()
  if (!recognitionRef.value || typeof ResizeObserver === 'undefined') return
  recognitionResizeObserver?.disconnect()
  recognitionResizeObserver = new ResizeObserver(() => {
    requestAnimationFrame(() => recognitionChart?.resize())
  })
  recognitionResizeObserver.observe(recognitionRef.value)
}

function resizeChart() {
  recognitionChart?.resize()
}

function recognitionOption(): ChartOption {
  const rows = recognitionChartRows.value
  const { min, max } = recognitionYAxisDomain(rows)
  const barStyle = recognitionBarStyle(rows.length)
  return {
    color: ['#ffbd76'],
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const item = Array.isArray(params) ? params[0] : params
        const row = rows[Number(item?.dataIndex ?? 0)]
        if (!row) return ''
        return `${row.batch_name}<br />标注准确率：${formatPercent(row.accuracy)}`
      },
    },
    grid: {
      top: 24,
      right: 10,
      bottom: 8,
      left: 12,
    },
    xAxis: {
      type: 'category',
      data: rows.map((item) => item.batch_name),
      axisLabel: { show: false },
      axisTick: { show: false },
      axisLine: { show: false },
    },
    yAxis: {
      type: 'value',
      min,
      max,
      axisLabel: { show: false },
      axisTick: { show: false },
      axisLine: { show: false },
      splitLine: { lineStyle: { color: '#eef2f6', type: 'dashed' } },
    },
    series: [
      {
        type: 'bar',
        data: rows.map((item) => item.accuracy),
        ...barStyle,
        label: {
          show: true,
          position: 'top',
          distance: 6,
          color: '#b7672e',
          fontWeight: 700,
          formatter: '{c}%',
        },
      },
    ],
  }
}

function recognitionYAxisDomain(rows: RecognitionAccuracyRow[]) {
  const values = rows.map((item) => item.accuracy).filter((value) => Number.isFinite(value))
  if (values.length === 0) return { min: 0, max: 100 }
  const minValue = Math.min(...values)
  const maxValue = Math.max(...values)
  const rawSpan = Math.max(maxValue - minValue, 0)
  const minSpan = 12
  const span = Math.max(rawSpan, minSpan)
  const padding = span * 0.22
  const center = (minValue + maxValue) / 2
  const nextMin = Math.max(0, Math.floor((center - span / 2 - padding) * 10) / 10)
  const nextMax = Math.min(100, Math.ceil((center + span / 2 + padding) * 10) / 10)
  if (nextMax - nextMin < minSpan) {
    return { min: Math.max(0, nextMax - minSpan), max: nextMax }
  }
  return { min: nextMin, max: nextMax }
}

function recognitionBarStyle(count: number) {
  if (count <= 3) return { barWidth: '42%', barMaxWidth: 34, barCategoryGap: '46%' }
  if (count <= 6) return { barWidth: '36%', barMaxWidth: 30, barCategoryGap: '54%' }
  return { barWidth: '30%', barMaxWidth: 26, barCategoryGap: '62%' }
}

function shortRecognitionBatchName(name: string) {
  return name.length > 6 ? `${name.slice(0, 6)}...` : name
}
</script>

<template>
  <section class="annotation-dashboard-panel annotation-group-panel">
    <div class="annotation-dashboard-panel-head">
      <strong>各批次识别准确率</strong>
      <span class="annotation-dashboard-head-actions">
        <span class="annotation-recognition-legend"><i />标注准确率</span>
        <button v-if="hasRecognitionDetail" class="annotation-overview-clear" type="button" @click="emit('show-detail')">
          查看全部
        </button>
      </span>
    </div>
    <div class="annotation-trend-metrics">
      <div>
        <strong>{{ formatPercent(recognitionSummary.average) }}</strong>
        <span>全量平均准确率</span>
      </div>
      <div>
        <strong class="annotation-trend-best" :title="recognitionSummary.best?.batch_name || '-'">
          <span class="annotation-trend-best-name">{{ recognitionSummary.best?.batch_name || '-' }}</span>
          <small class="annotation-trend-best-value">{{ formatPercent(recognitionSummary.best?.accuracy ?? 0) }}</small>
        </strong>
        <span>最高批次</span>
      </div>
      <div>
        <strong>{{ formatCount(recognitionSummary.total) }}</strong>
        <span>全量样本总数</span>
      </div>
    </div>
    <div v-if="recognitionChartRows.length > 0" class="annotation-recognition-chart-shell">
      <div ref="recognitionRef" class="annotation-chart annotation-group-chart" />
      <div class="annotation-recognition-x-labels" :style="recognitionXAxisGridStyle">
        <span v-for="item in recognitionChartRows" :key="item.batch_id" :title="item.batch_name">
          {{ shortRecognitionBatchName(item.batch_name) }}
        </span>
      </div>
    </div>
    <div v-else class="annotation-overview-empty">暂无识别准确率数据</div>
  </section>
</template>
