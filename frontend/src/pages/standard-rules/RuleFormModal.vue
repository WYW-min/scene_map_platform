<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { message } from 'ant-design-vue'
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons-vue'
import {
  createStandardRule,
  ruleTypeOptions,
  updateStandardRule,
  type RuleCategoryPath,
  type RuleFieldCandidate,
  type StandardRuleDetail,
  type StandardRuleItemPayload,
} from '../../api/standardRules'
import { type ProjectOption } from '../../api/projects'

const props = defineProps<{
  open: boolean
  mode: 'create' | 'edit'
  currentProject?: ProjectOption
  projectId?: number
  categoryPaths: RuleCategoryPath[]
  fieldCandidates: RuleFieldCandidate[]
  detail?: StandardRuleDetail | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  saved: []
}>()

const submitting = ref(false)
const form = reactive({
  projectId: undefined as number | undefined,
  tertiaryCategoryId: undefined as number | undefined,
  ruleName: '',
  ruleType: 'deterministic',
  referenceText: '',
  items: [] as StandardRuleItemPayload[],
})

const title = computed(() => (props.mode === 'create' ? '快速创建标准规则' : '编辑标准规则'))
const selectedCategory = computed(() =>
  props.categoryPaths.find((item) => item.level_3_id === form.tertiaryCategoryId),
)
const weightTotal = computed(() => form.items.reduce((sum, item) => sum + Number(item.weight || 0), 0))
const weightTotalState = computed(() => (weightTotal.value >= 80 && weightTotal.value <= 100 ? 'ok' : 'warn'))

watch(
  () => props.open,
  (open) => {
    if (open) resetForm()
  },
)

watch(
  () => props.fieldCandidates,
  () => {
    if (props.open && props.mode === 'create' && form.items.length === 0) {
      form.items = [makeDefaultItem(1)]
    }
  },
)

function resetForm() {
  if (props.mode === 'edit' && props.detail) {
    Object.assign(form, {
      projectId: props.detail.project_id,
      tertiaryCategoryId: props.detail.level_3_id,
      ruleName: props.detail.rule_name,
      ruleType: props.detail.rule_type,
      referenceText: props.detail.reference_text,
      items: props.detail.current_items.map((item) => ({
        source_field_name: item.source_field_name,
        field_type: item.field_type,
        field_label: item.field_label,
        operator: item.operator,
        compare_value: item.compare_value,
        compare_value_end: item.compare_value_end,
        weight: item.weight,
        logic_relation: item.logic_relation as 'and' | 'or' | '',
        remark: item.remark,
        sort_order: item.sort_order,
      })),
    })
    return
  }
  Object.assign(form, {
    projectId: props.projectId,
    tertiaryCategoryId: props.categoryPaths[0]?.level_3_id,
    ruleName: '',
    ruleType: 'deterministic',
    referenceText: '',
    items: [makeDefaultItem(1)],
  })
}

function makeDefaultItem(sortOrder: number): StandardRuleItemPayload {
  const field = props.fieldCandidates[0]
  return {
    source_field_name: field?.source_field_name ?? '',
    field_type: field?.field_type ?? '',
    field_label: field?.default_label ?? '',
    operator: field?.operators[0] ?? '包含',
    compare_value: '',
    compare_value_end: '',
    weight: sortOrder === 1 ? 100 : 20,
    logic_relation: '',
    remark: '',
    sort_order: sortOrder,
  }
}

function fieldByName(name: string) {
  return props.fieldCandidates.find((item) => item.source_field_name === name)
}

function operatorOptions(item: StandardRuleItemPayload) {
  return fieldByName(item.source_field_name)?.operators ?? []
}

function fieldKind(item: StandardRuleItemPayload) {
  return fieldByName(item.source_field_name)?.field_kind ?? 'text'
}

function handleFieldChange(item: StandardRuleItemPayload) {
  const field = fieldByName(item.source_field_name)
  if (!field) return
  item.field_type = field.field_type
  item.field_label = field.default_label
  item.operator = field.operators[0] ?? item.operator
  item.compare_value = ''
  item.compare_value_end = ''
}

function addRuleItem() {
  if (form.items.length === 1 && form.items[0].weight === 100) {
    form.items[0].weight = 60
    form.items[0].logic_relation = 'and'
  } else if (form.items.length > 0 && !form.items[form.items.length - 1].logic_relation) {
    form.items[form.items.length - 1].logic_relation = 'and'
  }
  form.items.push(makeDefaultItem(form.items.length + 1))
  normalizeSortOrders()
}

function removeRuleItem(index: number) {
  if (form.items.length === 1) {
    message.warning('至少保留一条规则项')
    return
  }
  form.items.splice(index, 1)
  normalizeSortOrders()
}

function normalizeSortOrders() {
  form.items.forEach((item, index) => {
    item.sort_order = index + 1
    if (index === form.items.length - 1) item.logic_relation = ''
  })
}

function validateBeforeSubmit() {
  if (!form.projectId) return '请选择所属项目'
  if (!form.tertiaryCategoryId) return '请选择三级分类'
  if (!form.ruleName.trim()) return '请填写规则名称'
  if (!form.items.length) return '请至少配置一条规则项'
  if (weightTotal.value < 80 || weightTotal.value > 100) return '规则项权重合计必须在80到100之间'
  const invalid = form.items.find((item, index) => {
    if (!item.source_field_name || !item.operator) return true
    if (item.operator !== '为空' && !item.compare_value.trim()) return true
    if (index < form.items.length - 1 && !item.logic_relation) return true
    return false
  })
  return invalid ? '请补全规则项字段、操作符、比较值和连接关系' : ''
}

async function submit(publish: boolean) {
  const error = validateBeforeSubmit()
  if (error) {
    message.warning(error)
    return
  }
  submitting.value = true
  try {
    normalizeSortOrders()
    const payload = {
      project_id: form.projectId!,
      tertiary_category_id: form.tertiaryCategoryId!,
      rule_name: form.ruleName,
      rule_type: form.ruleType,
      reference_text: form.referenceText,
      items: form.items,
    }
    const resp =
      props.mode === 'create'
        ? await createStandardRule({ ...payload, publish })
        : await updateStandardRule(props.detail!.id, payload)
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    message.success(props.mode === 'create' ? '标准规则已创建' : '标准规则已更新')
    emit('update:open', false)
    emit('saved')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <a-modal
    :open="open"
    width="1040px"
    :title="title"
    wrap-class-name="rule-form-modal-wrap"
    :closable="!submitting"
    :footer="null"
    :mask-closable="!submitting"
    @update:open="emit('update:open', $event)"
  >
    <div class="scene-modal-scope">
      <span>
        所属项目：{{ currentProject?.name ?? detail?.project_name ?? '未选择项目' }}
        <em v-if="currentProject?.project_code || detail?.project_code">
          （{{ currentProject?.project_code ?? detail?.project_code }}）
        </em>
      </span>
      <em v-if="currentProject">负责人：{{ currentProject.owner_name }}</em>
    </div>

    <a-form layout="vertical" class="rule-form-grid">
      <a-form-item label="三级分类" required>
        <a-select
          v-model:value="form.tertiaryCategoryId"
          show-search
          option-filter-prop="children"
          placeholder="请选择三级分类"
        >
          <a-select-option v-for="item in categoryPaths" :key="item.level_3_id" :value="item.level_3_id">
            {{ item.level_1_name }} / {{ item.level_2_name }} / {{ item.level_3_name }}
          </a-select-option>
        </a-select>
      </a-form-item>
      <a-form-item label="规则类型" required>
        <a-select v-model:value="form.ruleType" placeholder="请选择规则类型">
          <a-select-option v-for="item in ruleTypeOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </a-select-option>
        </a-select>
      </a-form-item>
      <a-form-item label="规则名称" required>
        <a-input v-model:value="form.ruleName" placeholder="请输入规则名称" />
      </a-form-item>
      <a-form-item label="场景分类路径">
        <div class="scene-readonly-control">
          {{
            selectedCategory
              ? `${selectedCategory.level_1_name} / ${selectedCategory.level_2_name} / ${selectedCategory.level_3_name}`
              : '请选择三级分类'
          }}
        </div>
      </a-form-item>
      <a-form-item class="rule-form-wide-field" label="参考数据/规则说明">
        <a-textarea
          v-model:value="form.referenceText"
          :rows="2"
          placeholder="可填写用于理解规则的参考样本或业务说明"
        />
      </a-form-item>
    </a-form>

    <div class="rule-item-head">
      <div>
        <strong>规则项</strong>
        <span :class="`rule-weight-${weightTotalState}`">权重合计：{{ weightTotal }}</span>
      </div>
      <a-button type="primary" ghost @click="addRuleItem">
        <template #icon><PlusOutlined /></template>
        添加规则项
      </a-button>
    </div>

    <div class="rule-item-list">
      <div v-for="(item, index) in form.items" :key="index" class="rule-item-row">
        <span class="rule-item-order">{{ index + 1 }}</span>
        <a-select
          v-model:value="item.source_field_name"
          show-search
          option-filter-prop="children"
          placeholder="规则项字段"
          @change="handleFieldChange(item)"
        >
          <a-select-option
            v-for="field in fieldCandidates"
            :key="field.source_field_name"
            :value="field.source_field_name"
          >
            {{ field.default_label }}（{{ field.source_field_name }}）
          </a-select-option>
        </a-select>
        <a-select v-model:value="item.operator" placeholder="操作符">
          <a-select-option v-for="operator in operatorOptions(item)" :key="operator" :value="operator">
            {{ operator }}
          </a-select-option>
        </a-select>
        <a-input
          v-if="item.operator === '为空'"
          value=""
          disabled
          placeholder="为空无需填写比较值"
        />
        <div v-else-if="item.operator === '介于' || item.operator === '不介于'" class="rule-between-inputs">
          <a-input
            v-model:value="item.compare_value"
            :placeholder="fieldKind(item) === 'datetime' ? '开始时间' : '起始值'"
          />
          <a-input
            v-model:value="item.compare_value_end"
            :placeholder="fieldKind(item) === 'datetime' ? '结束时间' : '结束值'"
          />
        </div>
        <a-input v-else v-model:value="item.compare_value" placeholder="比较值" />
        <a-input-number v-model:value="item.weight" :min="0" :max="100" class="rule-weight-input" />
        <a-select v-model:value="item.logic_relation" :disabled="index === form.items.length - 1">
          <a-select-option value="">无</a-select-option>
          <a-select-option value="and">且</a-select-option>
          <a-select-option value="or">或</a-select-option>
        </a-select>
        <a-input v-model:value="item.remark" placeholder="备注" />
        <a-button
          shape="circle"
          danger
          :title="form.items.length === 1 ? '至少保留一条规则项' : '删除规则项'"
          @click="removeRuleItem(index)"
        >
          <template #icon><DeleteOutlined /></template>
        </a-button>
      </div>
    </div>

    <div class="modal-footer-row">
      <a-button :disabled="submitting" @click="emit('update:open', false)">取消</a-button>
      <template v-if="mode === 'create'">
        <a-button :loading="submitting" @click="submit(false)">保存</a-button>
        <a-button type="primary" :loading="submitting" @click="submit(true)">保存并发布</a-button>
      </template>
      <a-button v-else type="primary" :loading="submitting" @click="submit(false)">确认</a-button>
    </div>
  </a-modal>
</template>
