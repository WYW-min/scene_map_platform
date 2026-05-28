<script setup lang="ts">
import { computed } from 'vue'
import type { AnnotationOverview } from '../../api/annotation'

const props = defineProps<{
  overview: AnnotationOverview | null
  loading: boolean
}>()

const emit = defineEmits<{
  'open-batch': [batchId: number]
}>()

const metricCards = computed(() => {
  const metrics = props.overview?.metrics
  return [
    { label: '标注完成率', value: `${metrics?.annotation_completion_rate ?? 0}%`, sub: `${metrics?.annotated_tasks ?? 0}/${metrics?.total_tasks ?? 0}` },
    { label: '识别准确率', value: `${metrics?.recognition_accuracy ?? 0}%`, sub: '通过样本 / 总样本' },
    { label: '预测有效率', value: `${metrics?.prediction_effective_rate ?? 0}%`, sub: '排除失败、其他和空值' },
    { label: '模型 / 规则准确率', value: `${metrics?.model_accuracy ?? 0}% / ${metrics?.rule_accuracy ?? 0}%`, sub: '按预测方式拆分' },
  ]
})

function openBatch(record: { batch_id: number }) {
  emit('open-batch', record.batch_id)
}
</script>

<template>
  <div class="annotation-overview" :aria-busy="loading">
    <div class="annotation-metric-grid">
      <div v-for="metric in metricCards" :key="metric.label" class="annotation-metric-card">
        <span>{{ metric.label }}</span>
        <strong>{{ metric.value }}</strong>
        <em>{{ metric.sub }}</em>
      </div>
    </div>
    <div class="annotation-overview-grid">
      <section class="annotation-panel">
        <div class="annotation-panel-head">
          <strong>批次准确率排行</strong>
        </div>
        <a-table
          class="scene-data-table"
          size="small"
          row-key="batch_id"
          :data-source="overview?.batch_rankings ?? []"
          :pagination="false"
          :loading="loading"
        >
          <a-table-column title="批次" data-index="batch_name">
            <template #default="{ record }">
              <button class="annotation-overview-batch-link" type="button" @click="openBatch(record)">
                {{ record.batch_name }}
              </button>
            </template>
          </a-table-column>
          <a-table-column title="准确率" data-index="accuracy" :width="100">
            <template #default="{ record }">{{ record.accuracy }}%</template>
          </a-table-column>
          <a-table-column title="进度" data-index="progress" :width="100">
            <template #default="{ record }">{{ record.progress }}%</template>
          </a-table-column>
        </a-table>
      </section>
      <section class="annotation-panel">
        <div class="annotation-panel-head">
          <strong>分类准确率</strong>
        </div>
        <a-table
          class="scene-data-table"
          size="small"
          row-key="level_3_name"
          :data-source="overview?.category_accuracy ?? []"
          :pagination="false"
          :loading="loading"
        >
          <a-table-column title="二级分类" data-index="level_2_name" />
          <a-table-column title="三级分类" data-index="level_3_name" />
          <a-table-column title="准确率" data-index="accuracy" :width="100">
            <template #default="{ record }">{{ record.accuracy }}%</template>
          </a-table-column>
        </a-table>
      </section>
    </div>
  </div>
</template>
