<script setup lang="ts">
import { computed } from 'vue'
import { DeleteOutlined } from '@ant-design/icons-vue'
import type { ProjectListItem } from '../../api/projects'
import ModuleEmptyState from '../../components/layout/ModuleEmptyState.vue'
import OverflowTooltip from '../../components/OverflowTooltip.vue'
import { formatBeijingDateTime } from '../../utils/dateTime'

const props = defineProps<{
  rows: ProjectListItem[]
  loading: boolean
  total: number
  current: number
  pageSize: number
  canEditProject: boolean
  canChangeProjectStatus: boolean
  canDeleteProject: boolean
}>()

const emit = defineEmits<{
  view: [record: ProjectListItem]
  edit: [record: ProjectListItem]
  toggleStatus: [record: ProjectListItem]
  delete: [record: ProjectListItem]
  pageChange: [page: number, pageSize: number]
}>()

const totalText = computed(() => `共 ${props.total} 条`)

function getStatusColor(status: string) {
  return status === 'enabled' ? 'success' : 'error'
}

function formatCreateTime(value: string) {
  return formatBeijingDateTime(value)
}

function handlePageChange(page: number, pageSize: number) {
  emit('pageChange', page, pageSize)
}
</script>

<template>
  <div class="project-list-band">
    <a-spin :spinning="loading">
      <ModuleEmptyState v-if="rows.length === 0" description="暂无项目信息" />
      <div v-else class="project-grid">
        <article v-for="project in rows" :key="project.id" class="project-card">
          <div class="project-card-accent" />
          <div class="project-card-body">
            <div class="project-card-head">
              <button class="project-title-button" type="button" @click="emit('view', project)">
                {{ project.project_name }}
              </button>
              <a-tag :color="getStatusColor(project.status)">{{ project.status_label }}</a-tag>
            </div>
            <div class="project-code" :title="project.project_code">{{ project.project_code }}</div>
            <div class="project-meta-stack">
              <div class="project-meta-line">
                <span>项目负责人</span>
                <strong>{{ project.owner_name }}</strong>
              </div>
              <div class="project-meta-line">
                <span>项目时间范围</span>
                <strong>{{ project.start_date }} ~ {{ project.end_date }}</strong>
              </div>
              <div class="project-meta-line">
                <span>创建人</span>
                <strong>{{ project.created_by }}</strong>
              </div>
              <div class="project-meta-line">
                <span>创建时间</span>
                <strong>{{ formatCreateTime(project.created_at) }}</strong>
              </div>
              <div class="project-meta-line project-meta-desc">
                <span>项目描述</span>
                <OverflowTooltip
                  :content="project.description || ''"
                  as="strong"
                  text-class="project-description-text"
                />
              </div>
            </div>
            <div class="project-card-actions">
              <a-button type="link" size="small" @click="emit('view', project)">
                详情
              </a-button>
              <a-button
                v-if="canEditProject"
                type="link"
                size="small"
                @click="emit('edit', project)"
              >
                编辑
              </a-button>
              <a-button
                v-if="canChangeProjectStatus"
                type="link"
                size="small"
                @click="emit('toggleStatus', project)"
              >
                {{ project.status === 'enabled' ? '停用' : '启用' }}
              </a-button>
              <a-tooltip v-if="canDeleteProject" title="删除">
                <a-button
                  aria-label="删除项目"
                  danger
                  size="small"
                  type="text"
                  @click="emit('delete', project)"
                >
                  <template #icon><DeleteOutlined /></template>
                </a-button>
              </a-tooltip>
            </div>
          </div>
        </article>
      </div>
    </a-spin>
    <div class="pagination-wrapper">
      <span>{{ totalText }}</span>
      <a-pagination
        :current="current"
        :page-size="pageSize"
        :total="total"
        :show-size-changer="false"
        show-less-items
        @change="handlePageChange"
      />
    </div>
  </div>
</template>
