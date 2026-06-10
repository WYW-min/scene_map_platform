<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { LegendComponent, TooltipComponent, type LegendComponentOption, type TooltipComponentOption } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { PieSeriesOption } from 'echarts/charts'
import type { ComposeOption, ECharts } from 'echarts/core'
import type { AnnotationOverview } from '../../../api/annotation'
import { formatCount, formatPercentValue } from './formatters'

echarts.use([PieChart, LegendComponent, TooltipComponent, CanvasRenderer])

type ChartOption = ComposeOption<LegendComponentOption | TooltipComponentOption | PieSeriesOption>

const props = defineProps<{
  overview: AnnotationOverview
}>()

const pieRef = ref<HTMLDivElement | null>(null)
let pieChart: ECharts | null = null

const totalTasks = computed(() => {
  const annotated = props.overview.annotated_distribution?.annotated ?? 0
  const unannotated = props.overview.annotated_distribution?.unannotated ?? 0
  return props.overview.metrics?.total_tasks ?? annotated + unannotated
})

const hasTaskData = computed(() => totalTasks.value > 0)

const distribution = computed(() => {
  const annotated = props.overview.annotated_distribution?.annotated ?? 0
  const unannotated = props.overview.annotated_distribution?.unannotated ?? 0
  return [
    { name: '已标注', value: annotated },
    { name: '未标注', value: unannotated },
  ]
})

const pieSummaryCards = computed(() => {
  const annotated = props.overview.annotated_distribution?.annotated ?? 0
  const unannotated = props.overview.annotated_distribution?.unannotated ?? 0
  return [
    { label: '总任务', value: formatCount(totalTasks.value), unit: '条' },
    { label: '已标注', value: formatCount(annotated), unit: '条' },
    { label: '未标注', value: formatCount(unannotated), unit: '条' },
  ]
})

onMounted(() => {
  renderPieChart()
  window.addEventListener('resize', resizeChart)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  pieChart?.dispose()
})

watch(
  () => props.overview,
  () => renderPieChart(),
  { deep: true },
)

async function renderPieChart() {
  await nextTick()
  if (!hasTaskData.value) {
    pieChart?.dispose()
    pieChart = null
    return
  }
  if (!pieRef.value) return
  pieChart ??= echarts.init(pieRef.value)
  pieChart.setOption(pieOption(), true)
}

function resizeChart() {
  pieChart?.resize()
}

function pieOption(): ChartOption {
  return {
    color: ['#f47b3a', '#ffbd76'],
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {c} 条 ({d}%)',
    },
    legend: {
      top: 6,
      left: 8,
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { color: '#667085', fontSize: 12 },
    },
    series: [
      {
        type: 'pie',
        radius: ['0%', '66%'],
        center: ['50%', '58%'],
        data: distribution.value,
        minShowLabelAngle: 10,
        label: {
          color: '#fff',
          position: 'inside',
          formatter: (params) => `${formatCount(Number(params.value ?? 0))}条\n${formatPercentValue(Number(params.percent ?? 0))}`,
          fontSize: 11,
          fontWeight: 700,
          textBorderColor: 'rgba(0, 0, 0, 0.18)',
          textBorderWidth: 2,
        },
        labelLine: { show: false },
        avoidLabelOverlap: true,
      },
    ],
  }
}
</script>

<template>
  <section class="annotation-dashboard-panel annotation-dashboard-pie-panel">
    <div class="annotation-dashboard-panel-head">
      <strong>总标注任务统计</strong>
    </div>
    <div v-if="hasTaskData" ref="pieRef" class="annotation-chart annotation-pie-chart" />
    <div v-else class="annotation-pie-empty">暂无标注任务数据</div>
    <div class="annotation-pie-summary">
      <div v-for="item in pieSummaryCards" :key="item.label" class="annotation-pie-summary-item">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}<small>{{ item.unit }}</small></strong>
      </div>
    </div>
  </section>
</template>
