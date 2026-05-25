<script setup lang="ts">
import { PlusOutlined, ThunderboltOutlined, UploadOutlined } from '@ant-design/icons-vue'
import ModuleListToolbar from '../../components/layout/ModuleListToolbar.vue'
import type { RuleStatus } from '../../api/standardRules'

type Option<T extends string | number = string | number> = {
  label: string
  value: T
}

type RuleFilters = {
  level1Id?: number
  level2Id?: number
  level3Id?: number
  area?: string
  status?: RuleStatus
  createdBy?: string
  keyword?: string
}

defineProps<{
  total: number
  filters: RuleFilters
  canCreate: boolean
  canImport: boolean
  ruleNameOptions: Option<string>[]
  createdByOptions: Option<string>[]
  statusOptions: Option<RuleStatus>[]
  level1Options: Option<number>[]
  level2Options: Option<number>[]
  level3Options: Option<number>[]
  areaOptions: Option<string>[]
}>()

const emit = defineEmits<{
  create: []
  batchImport: []
  ai: []
  query: []
  reset: []
  level1Change: []
  level2Change: []
  level3Change: []
}>()
</script>

<template>
  <div class="scene-filter-panel">
    <ModuleListToolbar class="rule-list-toolbar" title="规则列表" :summary="`共 ${total} 条标准规则`">
      <template #actions>
        <a-space>
          <a-button v-if="canCreate" type="primary" @click="emit('create')">
            <template #icon><PlusOutlined /></template>
            快速创建
          </a-button>
          <a-button v-if="canImport" @click="emit('batchImport')">
            <template #icon><UploadOutlined /></template>
            批量导入
          </a-button>
          <a-button class="rule-ai-button" @click="emit('ai')">
            <template #icon><ThunderboltOutlined /></template>
            AI 扩写
          </a-button>
        </a-space>
      </template>
    </ModuleListToolbar>

    <div class="rule-filter-band">
      <label class="scene-filter-field">
        <span>规则名称</span>
        <a-select
          v-model:value="filters.keyword"
          allow-clear
          class="scene-filter-control"
          option-filter-prop="children"
          placeholder="请选择规则名称"
          show-search
        >
          <a-select-option v-for="item in ruleNameOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>创建人</span>
        <a-select
          v-model:value="filters.createdBy"
          allow-clear
          class="scene-filter-control"
          option-filter-prop="children"
          placeholder="请选择创建人"
          show-search
        >
          <a-select-option v-for="item in createdByOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>规则状态</span>
        <a-select
          v-model:value="filters.status"
          allow-clear
          class="scene-filter-control"
          placeholder="请选择规则状态"
        >
          <a-select-option v-for="item in statusOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>一级分类</span>
        <a-select
          v-model:value="filters.level1Id"
          allow-clear
          class="scene-filter-control"
          option-filter-prop="children"
          placeholder="请选择一级分类"
          show-search
          @change="emit('level1Change')"
        >
          <a-select-option v-for="item in level1Options" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>二级分类</span>
        <a-select
          v-model:value="filters.level2Id"
          allow-clear
          class="scene-filter-control"
          :disabled="!filters.level1Id"
          option-filter-prop="children"
          placeholder="请选择二级分类"
          show-search
          @change="emit('level2Change')"
        >
          <a-select-option v-for="item in level2Options" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>三级分类</span>
        <a-select
          v-model:value="filters.level3Id"
          allow-clear
          class="scene-filter-control"
          :disabled="!filters.level2Id"
          option-filter-prop="children"
          placeholder="请选择三级分类"
          show-search
          @change="emit('level3Change')"
        >
          <a-select-option v-for="item in level3Options" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <label class="scene-filter-field">
        <span>地域</span>
        <a-select
          v-model:value="filters.area"
          allow-clear
          class="scene-filter-control"
          option-filter-prop="children"
          placeholder="请选择地域"
          show-search
        >
          <a-select-option v-for="item in areaOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </label>
      <a-space class="scene-filter-actions">
        <a-button type="primary" @click="emit('query')">查询</a-button>
        <a-button @click="emit('reset')">重置</a-button>
      </a-space>
    </div>
  </div>
</template>
