<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, PieChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
  type GridComponentOption,
  type LegendComponentOption,
  type TooltipComponentOption,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { BarSeriesOption, PieSeriesOption } from 'echarts/charts'
import type { ComposeOption, ECharts } from 'echarts/core'
import dayjs from 'dayjs'
import type { AnnotationOverview } from '../../api/annotation'

echarts.use([BarChart, PieChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

type ChartOption = ComposeOption<
  GridComponentOption | LegendComponentOption | TooltipComponentOption | BarSeriesOption | PieSeriesOption
>
type TaskScope = 'all' | 'mine'
type MyTaskBatch = AnnotationOverview['my_task_batches'][number]
type MyTaskTableRow = MyTaskBatch | { __placeholder: true; __placeholder_key: string }
type GroupAccuracyRow = AnnotationOverview['group_accuracy'][number]

const RANKING_PREVIEW_LIMIT = 5
const GROUP_PREVIEW_LIMIT = 4
const ITEM_BATCH_PREVIEW_LIMIT = 5
const ITEM_LABEL_PREVIEW_LIMIT = 3
const MY_TASK_MIN_ROWS = 6
const MY_TASK_ROW_HEIGHT = 42

const props = defineProps<{
  overview: AnnotationOverview | null
  loading: boolean
}>()

const emit = defineEmits<{
  'open-batch': [batchId: number, taskScope?: TaskScope]
}>()

const pieRef = ref<HTMLDivElement | null>(null)
const groupRef = ref<HTMLDivElement | null>(null)
const selectedBatchId = ref<number | null>(null)
const rankingDetailOpen = ref(false)
const groupDetailOpen = ref(false)
const itemAccuracyDetailOpen = ref(false)
let pieChart: ECharts | null = null
let groupChart: ECharts | null = null

const metrics = computed(() => props.overview?.metrics)
const myMetrics = computed(() => props.overview?.my_metrics)
const rankings = computed(() => props.overview?.batch_rankings ?? [])
const rankingPreviewRows = computed(() => rankings.value.slice(0, RANKING_PREVIEW_LIMIT))
const hasRankingDetail = computed(() => rankings.value.length > RANKING_PREVIEW_LIMIT)
const selectedRanking = computed(() =>
  rankings.value.find((item) => item.batch_id === selectedBatchId.value) ?? null,
)
const groupRows = computed(() =>
  selectedRanking.value?.group_accuracy?.length
    ? selectedRanking.value.group_accuracy
    : props.overview?.group_accuracy ?? [],
)
const groupPreviewRows = computed(() => compactGroupRows(groupRows.value, GROUP_PREVIEW_LIMIT))
const groupDetailRows = computed(() => sortGroupRows(groupRows.value))
const hasGroupDetail = computed(() => groupRows.value.length > GROUP_PREVIEW_LIMIT)
const annotationItemRows = computed(() => props.overview?.annotation_item_accuracy_by_batch ?? [])
const annotationItemLabels = computed(() => {
  const labels: string[] = []
  annotationItemRows.value.forEach((row) => {
    row.items.forEach((item) => {
      if (!labels.includes(item.item_label)) labels.push(item.item_label)
    })
  })
  return labels
})
const annotationItemPreviewRows = computed(() => annotationItemRows.value.slice(0, ITEM_BATCH_PREVIEW_LIMIT))
const annotationItemPreviewLabels = computed(() => annotationItemLabels.value.slice(0, ITEM_LABEL_PREVIEW_LIMIT))
const hasItemAccuracyDetail = computed(
  () => annotationItemRows.value.length > ITEM_BATCH_PREVIEW_LIMIT || annotationItemLabels.value.length > ITEM_LABEL_PREVIEW_LIMIT,
)
const annotationItemPreviewGridStyle = computed(() => ({
  gridTemplateColumns: `minmax(104px, 1fr) repeat(${Math.max(annotationItemPreviewLabels.value.length, 1)}, minmax(74px, 0.85fr))`,
}))
const annotationItemFullGridStyle = computed(() => ({
  gridTemplateColumns: `minmax(160px, 1.1fr) repeat(${Math.max(annotationItemLabels.value.length, 1)}, minmax(116px, 1fr))`,
}))
const myTaskBatches = computed(() => props.overview?.my_task_batches ?? [])
const myTaskRows = computed<MyTaskTableRow[]>(() => {
  const rows: MyTaskTableRow[] = [...myTaskBatches.value]
  const missing = Math.max(MY_TASK_MIN_ROWS - rows.length, 0)
  for (let index = 0; index < missing; index += 1) {
    rows.push({ __placeholder: true, __placeholder_key: `empty-${index}` })
  }
  return rows
})
const myTaskTableScroll = { x: 'max-content', y: MY_TASK_MIN_ROWS * MY_TASK_ROW_HEIGHT }
const distribution = computed(() => {
  const annotated = props.overview?.annotated_distribution?.annotated ?? 0
  const unannotated = props.overview?.annotated_distribution?.unannotated ?? 0
  return [
    { name: '已标注', value: annotated },
    { name: '未标注', value: unannotated },
  ]
})
const selectedScopeText = computed(() =>
  selectedRanking.value ? `当前批次：${selectedRanking.value.batch_name}` : '当前范围：全部批次',
)
const groupTitle = computed(() =>
  props.overview?.group_field_label
    ? `${props.overview.group_field_label}识别准确率分布图`
    : '分组字段识别准确率分布图',
)
const groupEmptyText = computed(() =>
  props.overview?.group_field_name
    ? '暂无可统计的分组数据'
    : '请在项目信息中配置概览分组字段',
)
const myMetricCards = computed(() => [
  { label: '被分配任务数', value: formatCount(myMetrics.value?.assigned_tasks ?? 0) },
  { label: '已标注任务数', value: formatCount(myMetrics.value?.annotated_tasks ?? 0) },
  { label: '待完成任务数', value: formatCount(myMetrics.value?.pending_tasks ?? 0) },
  { label: '任务完成率', value: formatPercent(myMetrics.value?.completion_rate ?? 0) },
  { label: '质检合格率', value: nullablePercent(myMetrics.value?.quality_pass_rate) },
])
const myTaskTableLocale = { emptyText: '暂无分配给我的标注任务' }

onMounted(() => {
  renderCharts()
  window.addEventListener('resize', resizeCharts)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  pieChart?.dispose()
  groupChart?.dispose()
})

watch(
  () => props.overview,
  () => {
    if (!rankings.value.some((item) => item.batch_id === selectedBatchId.value)) {
      selectedBatchId.value = null
    }
    void renderCharts()
  },
  { deep: true },
)

watch(groupPreviewRows, () => {
  void renderGroupChart()
})

async function renderCharts() {
  await nextTick()
  renderPieChart()
  renderGroupChart()
}

function renderPieChart() {
  if (!pieRef.value) return
  pieChart ??= echarts.init(pieRef.value)
  pieChart.setOption(pieOption(), true)
}

async function renderGroupChart() {
  await nextTick()
  if (!groupRef.value) return
  groupChart ??= echarts.init(groupRef.value)
  groupChart.setOption(groupOption(), true)
}

function resizeCharts() {
  pieChart?.resize()
  groupChart?.resize()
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

function groupOption(): ChartOption {
  const rows = groupPreviewRows.value
  return {
    color: ['#f47b3a'],
    tooltip: {
      trigger: 'axis',
      valueFormatter: (value) => `${value}%`,
    },
    grid: {
      top: 24,
      right: 10,
      bottom: 34,
      left: 12,
    },
    xAxis: {
      type: 'category',
      data: rows.map((item) => item.group_value),
      axisLabel: {
        color: '#8a96a8',
        interval: 0,
        overflow: 'truncate',
        width: 76,
      },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      axisLabel: { show: false },
      axisTick: { show: false },
      axisLine: { show: false },
      splitLine: { lineStyle: { color: '#eef2f6', type: 'dashed' } },
    },
    series: [
      {
        type: 'bar',
        data: rows.map((item) => item.accuracy),
        barMaxWidth: 46,
        label: {
          show: true,
          position: 'top',
          distance: 4,
          color: '#9a4a18',
          fontWeight: 700,
          formatter: '{c}%',
        },
      },
    ],
  }
}

function toggleRanking(batchId: number) {
  selectedBatchId.value = selectedBatchId.value === batchId ? null : batchId
}

function openBatch(batchId: number, scope: TaskScope = 'all') {
  emit('open-batch', batchId, scope)
}

function myTaskRowKey(record: MyTaskTableRow) {
  return isMyTaskPlaceholder(record) ? record.__placeholder_key : record.batch_id
}

function isMyTaskPlaceholder(record: MyTaskTableRow): record is { __placeholder: true; __placeholder_key: string } {
  return '__placeholder' in record
}

function formatCount(value: number) {
  return Number(value || 0).toLocaleString()
}

function formatPercent(value: number) {
  return `${Number(value || 0)}%`
}

function nullablePercent(value: number | null | undefined) {
  return value === null || value === undefined ? 'NA' : formatPercent(value)
}

function formatPercentValue(value: number) {
  return `${Number(value || 0).toFixed(1).replace(/\.0$/, '')}%`
}

function formatDate(value: string) {
  const parsed = dayjs(value)
  return parsed.isValid() ? parsed.format('YYYY-MM-DD') : value
}

function shortBatchCode(value: string) {
  const batchIndex = value.indexOf('.BATCH-')
  if (batchIndex >= 0) return value.slice(batchIndex + '.BATCH-'.length)
  if (value.startsWith('BATCH-')) return value.slice('BATCH-'.length)
  return value
}

function sortGroupRows(rows: GroupAccuracyRow[]) {
  return [...rows].sort((left, right) => (right.total - left.total) || (right.accuracy - left.accuracy))
}

function compactGroupRows(rows: GroupAccuracyRow[], limit: number): GroupAccuracyRow[] {
  const sortedRows = sortGroupRows(rows)
  if (sortedRows.length <= limit) return sortedRows
  const visibleRows = sortedRows.slice(0, limit)
  const restRows = sortedRows.slice(limit)
  const restTotal = restRows.reduce((sum, item) => sum + item.total, 0)
  const restPassed = restRows.reduce((sum, item) => sum + item.passed, 0)
  return [
    ...visibleRows,
    {
      group_value: '其他',
      total: restTotal,
      passed: restPassed,
      accuracy: percentRate(restPassed, restTotal),
    },
  ]
}

function percentRate(numerator: number, denominator: number) {
  if (denominator <= 0) return 0
  return Math.round((numerator / denominator) * 10000) / 100
}
</script>

<template>
  <div class="annotation-overview" :aria-busy="loading">
    <section class="annotation-overview-section">
      <div class="annotation-overview-section-head">
        <strong>大盘数据</strong>
      </div>
      <div class="annotation-dashboard-grid">
        <section class="annotation-dashboard-panel annotation-dashboard-pie-panel">
          <div class="annotation-dashboard-panel-head">
            <strong>已标注 / 未标注分布</strong>
          </div>
          <div ref="pieRef" class="annotation-chart annotation-pie-chart" />
        </section>

        <section class="annotation-dashboard-panel annotation-ranking-panel">
          <div class="annotation-dashboard-panel-head">
            <strong>整体准确率排行榜</strong>
            <span class="annotation-dashboard-head-actions">
              <button
                v-if="selectedRanking"
                class="annotation-overview-clear"
                type="button"
                @click="selectedBatchId = null"
              >
                取消筛选
              </button>
              <button
                v-if="hasRankingDetail"
                class="annotation-overview-clear"
                type="button"
                @click="rankingDetailOpen = true"
              >
                查看全部
              </button>
            </span>
          </div>
          <div class="annotation-ranking-board">
            <div class="annotation-ranking-header">
              <span>批次ID（简写）</span>
              <span>批次名称</span>
              <span>标注准确率</span>
              <span>标注覆盖率</span>
              <span>标注条数</span>
            </div>
            <button
              v-for="item in rankingPreviewRows"
              :key="item.batch_id"
              class="annotation-ranking-row"
              :class="{ 'is-active': selectedBatchId === item.batch_id }"
              type="button"
              @click="toggleRanking(item.batch_id)"
            >
              <span :title="item.batch_code">{{ shortBatchCode(item.batch_code) }}</span>
              <strong>{{ item.batch_name }}</strong>
              <em>
                {{ formatPercent(item.accuracy) }}
                <i><b :style="{ width: `${item.accuracy}%` }" /></i>
              </em>
              <span>{{ formatPercent(item.coverage) }}</span>
              <span>{{ formatCount(item.annotated_count) }}</span>
            </button>
            <div v-if="rankings.length === 0" class="annotation-overview-empty">暂无批次数据</div>
          </div>
        </section>

        <section class="annotation-dashboard-panel annotation-group-panel">
          <div class="annotation-dashboard-panel-head">
            <strong>{{ groupTitle }}</strong>
            <span class="annotation-dashboard-head-actions">
              <span>{{ selectedScopeText }}</span>
              <button
                v-if="hasGroupDetail"
                class="annotation-overview-clear"
                type="button"
                @click="groupDetailOpen = true"
              >
                查看全部
              </button>
            </span>
          </div>
          <div class="annotation-trend-metrics">
            <div>
              <strong>{{ formatPercent(selectedRanking?.accuracy ?? metrics?.recognition_accuracy ?? 0) }}</strong>
              <span>整体准确率</span>
            </div>
            <div>
              <strong>{{ formatPercent(metrics?.model_accuracy ?? 0) }}</strong>
              <span>模型识别准确率</span>
            </div>
            <div>
              <strong>{{ formatPercent(metrics?.rule_accuracy ?? 0) }}</strong>
              <span>规则识别准确率</span>
            </div>
            <div>
              <strong>{{ formatPercent(selectedRanking?.coverage ?? metrics?.annotation_completion_rate ?? 0) }}</strong>
              <span>标注覆盖率</span>
            </div>
          </div>
          <div v-if="groupPreviewRows.length > 0" ref="groupRef" class="annotation-chart annotation-group-chart" />
          <div v-else class="annotation-overview-empty">{{ groupEmptyText }}</div>
        </section>

        <section class="annotation-dashboard-panel annotation-item-accuracy-panel">
          <div class="annotation-dashboard-panel-head">
            <strong>各批次标注项准确率</strong>
            <button
              v-if="hasItemAccuracyDetail"
              class="annotation-overview-clear"
              type="button"
              @click="itemAccuracyDetailOpen = true"
            >
              查看全部
            </button>
          </div>
          <div class="annotation-item-accuracy-board">
            <div class="annotation-item-accuracy-header" :style="annotationItemPreviewGridStyle">
              <span>批次</span>
              <span v-for="label in annotationItemPreviewLabels" :key="label">{{ label }}</span>
            </div>
            <div
              v-for="(row, index) in annotationItemPreviewRows"
              :key="row.batch_id"
              class="annotation-item-accuracy-row"
              :style="annotationItemPreviewGridStyle"
            >
              <button type="button" @click="openBatch(row.batch_id)">
                <i v-if="index < 3">{{ index + 1 }}</i>
                <strong>{{ row.batch_name }}</strong>
              </button>
              <div v-for="label in annotationItemPreviewLabels" :key="label" class="annotation-item-meter">
                <template v-if="row.items.find((item) => item.item_label === label)">
                  <span>{{ formatPercent(row.items.find((item) => item.item_label === label)?.accuracy ?? 0) }}</span>
                  <em>
                    <b
                      :style="{
                        width: `${row.items.find((item) => item.item_label === label)?.accuracy ?? 0}%`,
                      }"
                    />
                  </em>
                </template>
                <template v-else>
                  <span>NA</span>
                  <em><b style="width: 0" /></em>
                </template>
              </div>
            </div>
            <div v-if="annotationItemRows.length === 0" class="annotation-overview-empty">暂无标注项准确率数据</div>
          </div>
        </section>
      </div>
    </section>

    <section class="annotation-overview-section">
      <div class="annotation-overview-section-head">
        <strong>我的标注</strong>
      </div>
      <div class="annotation-my-metrics">
        <div v-for="metric in myMetricCards" :key="metric.label" class="annotation-my-metric-card">
          <strong>{{ metric.value }}</strong>
          <span>{{ metric.label }}</span>
        </div>
      </div>

      <section class="annotation-my-task-panel">
        <a-table
          class="scene-data-table annotation-my-task-table"
          size="small"
          :row-key="myTaskRowKey"
          :data-source="myTaskRows"
          :pagination="false"
          :loading="loading"
          :locale="myTaskTableLocale"
          :scroll="myTaskTableScroll"
        >
          <a-table-column title="序号" data-index="index" :width="72">
            <template #default="{ record, index }">
              <strong v-if="!isMyTaskPlaceholder(record)" class="annotation-row-index">
                {{ String(index + 1).padStart(2, '0') }}
              </strong>
            </template>
          </a-table-column>
          <a-table-column title="批次" data-index="batch_name" :width="190">
            <template #default="{ record }">
              <button
                v-if="!isMyTaskPlaceholder(record)"
                class="annotation-overview-batch-link"
                type="button"
                @click="openBatch(record.batch_id, 'mine')"
              >
                {{ record.batch_name }}
              </button>
            </template>
          </a-table-column>
          <a-table-column title="创建人" data-index="created_by" :width="110">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : record.created_by }}</template>
          </a-table-column>
          <a-table-column title="创建时间" data-index="created_at" :width="130">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatDate(record.created_at) }}</template>
          </a-table-column>
          <a-table-column title="被分配任务条数" data-index="assigned_count" :width="130">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatCount(record.assigned_count) }}</template>
          </a-table-column>
          <a-table-column title="标注条数" data-index="annotated_count" :width="110">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatCount(record.annotated_count) }}</template>
          </a-table-column>
          <a-table-column title="批次状态" data-index="status_label" :width="120">
            <template #default="{ record }">
              <span v-if="!isMyTaskPlaceholder(record)" class="annotation-status" :class="record.status">
                {{ record.status_label }}
              </span>
            </template>
          </a-table-column>
          <a-table-column title="完成度" data-index="completion_rate" :width="100">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : formatPercent(record.completion_rate) }}</template>
          </a-table-column>
          <a-table-column title="质检合格率" data-index="quality_pass_rate" :width="110">
            <template #default="{ record }">{{ isMyTaskPlaceholder(record) ? '' : nullablePercent(record.quality_pass_rate) }}</template>
          </a-table-column>
          <a-table-column title="操作" :width="100">
            <template #default="{ record }">
              <button
                v-if="!isMyTaskPlaceholder(record)"
                class="annotation-overview-detail-link"
                type="button"
                @click="openBatch(record.batch_id, 'mine')"
              >
                查看详情
              </button>
            </template>
          </a-table-column>
        </a-table>
      </section>
    </section>

    <a-modal
      v-if="rankingDetailOpen"
      v-model:open="rankingDetailOpen"
      title="整体准确率排行榜"
      :width="980"
      :footer="null"
      wrap-class-name="annotation-overview-detail-modal-wrap"
    >
      <div class="annotation-overview-modal-board annotation-ranking-modal-board">
        <div class="annotation-ranking-header annotation-ranking-modal-header">
          <span>批次ID</span>
          <span>批次名称</span>
          <span>标注准确率</span>
          <span>标注覆盖率</span>
          <span>标注条数</span>
        </div>
        <button
          v-for="item in rankings"
          :key="item.batch_id"
          class="annotation-ranking-row annotation-ranking-modal-row"
          :class="{ 'is-active': selectedBatchId === item.batch_id }"
          type="button"
          @click="toggleRanking(item.batch_id)"
        >
          <span :title="item.batch_code">{{ item.batch_code }}</span>
          <strong>{{ item.batch_name }}</strong>
          <em>
            {{ formatPercent(item.accuracy) }}
            <i><b :style="{ width: `${item.accuracy}%` }" /></i>
          </em>
          <span>{{ formatPercent(item.coverage) }}</span>
          <span>{{ formatCount(item.annotated_count) }}条</span>
        </button>
      </div>
    </a-modal>

    <a-modal
      v-if="groupDetailOpen"
      v-model:open="groupDetailOpen"
      :title="groupTitle"
      :width="820"
      :footer="null"
      wrap-class-name="annotation-overview-detail-modal-wrap"
    >
      <div class="annotation-overview-modal-board annotation-group-modal-board">
        <div class="annotation-group-modal-header">
          <span>分组字段值</span>
          <span>样本数</span>
          <span>通过数</span>
          <span>识别准确率</span>
        </div>
        <div v-for="item in groupDetailRows" :key="item.group_value" class="annotation-group-modal-row">
          <strong :title="item.group_value">{{ item.group_value }}</strong>
          <span>{{ formatCount(item.total) }}条</span>
          <span>{{ formatCount(item.passed) }}条</span>
          <em>
            {{ formatPercent(item.accuracy) }}
            <i><b :style="{ width: `${item.accuracy}%` }" /></i>
          </em>
        </div>
      </div>
    </a-modal>

    <a-modal
      v-if="itemAccuracyDetailOpen"
      v-model:open="itemAccuracyDetailOpen"
      title="各批次标注项准确率"
      :width="1080"
      :footer="null"
      wrap-class-name="annotation-overview-detail-modal-wrap"
    >
      <div class="annotation-overview-modal-board annotation-item-accuracy-modal-board">
        <div class="annotation-item-accuracy-header" :style="annotationItemFullGridStyle">
          <span>批次</span>
          <span v-for="label in annotationItemLabels" :key="label">{{ label }}</span>
        </div>
        <div
          v-for="(row, index) in annotationItemRows"
          :key="row.batch_id"
          class="annotation-item-accuracy-row"
          :style="annotationItemFullGridStyle"
        >
          <button type="button" @click="openBatch(row.batch_id)">
            <i v-if="index < 3">{{ index + 1 }}</i>
            <strong>{{ row.batch_name }}</strong>
          </button>
          <div v-for="label in annotationItemLabels" :key="label" class="annotation-item-meter">
            <template v-if="row.items.find((item) => item.item_label === label)">
              <span>{{ formatPercent(row.items.find((item) => item.item_label === label)?.accuracy ?? 0) }}</span>
              <em>
                <b
                  :style="{
                    width: `${row.items.find((item) => item.item_label === label)?.accuracy ?? 0}%`,
                  }"
                />
              </em>
            </template>
            <template v-else>
              <span>NA</span>
              <em><b style="width: 0" /></em>
            </template>
          </div>
        </div>
      </div>
    </a-modal>
  </div>
</template>
