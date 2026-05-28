<script setup lang="ts">
import ModuleEmptyState from '../../components/layout/ModuleEmptyState.vue'
import type { StandardRuleListItem } from '../../api/standardRules'
import { shortBusinessCode } from '../../utils/businessCode'

const props = defineProps<{
  rows: StandardRuleListItem[]
  loading: boolean
  emptyText: string
  total: number
  page: number
  pageSize: number
  canEdit: boolean
  canChangeStatus: boolean
  canDelete: boolean
}>()

const emit = defineEmits<{
  detail: [record: StandardRuleListItem]
  edit: [record: StandardRuleListItem]
  publish: [record: StandardRuleListItem]
  offline: [record: StandardRuleListItem]
  delete: [record: StandardRuleListItem]
  pageChange: [page: number]
}>()

function rowIndex(index: number) {
  return (props.page - 1) * props.pageSize + index + 1
}

function formatDateTime(value: string) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}
</script>

<template>
  <div class="rule-card-band">
    <ModuleEmptyState v-if="loading" compact description="标准规则加载中..." />
    <ModuleEmptyState v-else-if="!rows.length" compact :description="emptyText" />
    <div v-else class="rule-card-list">
      <article
        v-for="(record, index) in rows"
        :key="record.id"
        class="rule-card-row"
        role="button"
        tabindex="0"
        @click="emit('detail', record)"
        @keydown.enter.prevent="emit('detail', record)"
        @keydown.space.prevent="emit('detail', record)"
      >
        <div class="rule-card-title-box">
          <div class="rule-card-index">{{ rowIndex(index) }}</div>
          <div class="rule-name-cell">
            <span class="rule-name-button">
              {{ record.rule_name }}
            </span>
            <span class="rule-version-line">
              <strong>{{ record.current_version_label || '-' }}</strong>
              <i>·</i>
              <em>共 {{ record.version_count || 1 }} 版</em>
            </span>
            <a-tooltip :title="record.rule_code">
              <span class="rule-card-code">{{ shortBusinessCode(record.rule_code) }}</span>
            </a-tooltip>
          </div>
        </div>
        <div class="rule-card-body">
          <div class="rule-card-meta-grid">
            <div class="rule-card-attribute-group">
              <div class="rule-card-info-item">
                <span>规则类型</span>
                <strong>{{ record.rule_type_label || '-' }}</strong>
              </div>
              <div class="rule-card-info-item">
                <span>一级分类</span>
                <a-tooltip :title="record.level_1_name">
                  <strong>{{ record.level_1_name || '-' }}</strong>
                </a-tooltip>
              </div>
              <div class="rule-card-info-item">
                <span>二级分类</span>
                <a-tooltip :title="record.level_2_name">
                  <strong>{{ record.level_2_name || '-' }}</strong>
                </a-tooltip>
              </div>
              <div class="rule-card-info-item">
                <span>三级分类</span>
                <a-tooltip :title="record.level_3_name">
                  <strong>{{ record.level_3_name || '-' }}</strong>
                </a-tooltip>
              </div>
              <div class="rule-card-info-item">
                <span>地域</span>
                <strong>{{ record.area || '-' }}</strong>
              </div>
              <div class="rule-card-info-item">
                <span>规则项信息</span>
                <strong>{{ record.item_count }} 项</strong>
                <strong>总权重 {{ record.weight_total }}%</strong>
              </div>
            </div>
            <div class="rule-card-audit-group">
              <div class="rule-card-info-item">
                <span>创建信息</span>
                <strong>{{ record.created_by || '-' }}</strong>
                <strong>{{ formatDateTime(record.created_at) }}</strong>
              </div>
              <div class="rule-card-info-item">
                <span>最近编辑</span>
                <strong>{{ record.last_edited_by || '-' }}</strong>
                <strong>{{ formatDateTime(record.last_edited_at) }}</strong>
              </div>
            </div>
            <div class="rule-card-info-item rule-card-status">
              <span>当前状态</span>
              <strong :class="`rule-status-badge ${record.status}`">{{ " " + record.status_label }}</strong>
              <a-space class="scene-action-buttons rule-action-buttons" @click.stop>
                <a-button size="small" @click="emit('detail', record)">详情</a-button>
                <a-button v-if="canEdit" size="small" @click="emit('edit', record)">编辑</a-button>
                <a-button
                  v-if="canChangeStatus && record.status !== 'active'"
                  size="small"
                  @click="emit('publish', record)"
                >
                  发布
                </a-button>
                <a-button
                  v-if="canChangeStatus && record.status === 'active'"
                  size="small"
                  @click="emit('offline', record)"
                >
                  下线
                </a-button>
                <a-button
                  v-if="canDelete"
                  size="small"
                  danger
                  @click="emit('delete', record)"
                >
                  删除
                </a-button>
              </a-space>
            </div>
          </div>
        </div>
      </article>
    </div>
    <div v-if="total > pageSize" class="rule-card-pagination">
      <a-pagination
        :current="page"
        :page-size="pageSize"
        :show-size-changer="false"
        :total="total"
        @change="emit('pageChange', $event)"
      />
    </div>
  </div>
</template>
