<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import {
  createSceneCategory,
  fetchLevel1Candidates,
  fetchLevel2Candidates,
  sceneAreas,
  type CategoryCandidate,
  type SceneArea,
} from '../../api/sceneCategories'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'

const props = defineProps<{
  open: boolean
  projectId?: number
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  created: []
}>()

const createStep = ref(0)
const level1Options = ref<CategoryCandidate[]>([])
const level2Options = ref<CategoryCandidate[]>([])
const createSubmitting = ref(false)
const { runOnce } = useActionGuard()
const createForm = reactive({
  projectId: undefined as number | undefined,
  level1Mode: 'existing' as 'existing' | 'new',
  level1Id: undefined as number | undefined,
  level1Name: '',
  level1Definition: '',
  level2Mode: 'existing' as 'existing' | 'new',
  level2Id: undefined as number | undefined,
  level2Name: '',
  level2Definition: '',
  level3Name: '',
  level3Definition: '',
  keywordsText: '',
  area: '中国大陆' as SceneArea,
  remark: '',
})

const selectedLevel1 = computed(() =>
  level1Options.value.find((item) => item.id === createForm.level1Id),
)
const selectedLevel2 = computed(() =>
  level2Options.value.find((item) => item.id === createForm.level2Id),
)

watch(
  () => props.open,
  async (open) => {
    if (open) {
      await resetCreateForm()
    }
  },
)

watch(
  () => createForm.level1Id,
  async () => {
    if (createForm.level1Mode === 'existing' && createForm.level1Id) {
      await loadLevel2Options(createForm.level1Id)
    }
  },
)

async function resetCreateForm() {
  createStep.value = 0
  Object.assign(createForm, {
    projectId: props.projectId,
    level1Mode: 'existing',
    level1Id: undefined,
    level1Name: '',
    level1Definition: '',
    level2Mode: 'existing',
    level2Id: undefined,
    level2Name: '',
    level2Definition: '',
    level3Name: '',
    level3Definition: '',
    keywordsText: '',
    area: '中国大陆',
    remark: '',
  })
  await handleCreateProjectChange()
}

async function handleCreateProjectChange() {
  level1Options.value = []
  level2Options.value = []
  createForm.level1Id = undefined
  createForm.level2Id = undefined
  if (!createForm.projectId) return
  level1Options.value = await fetchLevel1Candidates(createForm.projectId)
  if (level1Options.value.length > 0) {
    createForm.level1Mode = 'existing'
    createForm.level1Id = level1Options.value[0].id
    await loadLevel2Options(createForm.level1Id)
  } else {
    createForm.level1Mode = 'new'
    createForm.level2Mode = 'new'
  }
}

async function loadLevel2Options(level1Id: number) {
  level2Options.value = await fetchLevel2Candidates(level1Id)
  if (level2Options.value.length > 0) {
    createForm.level2Mode = 'existing'
    createForm.level2Id = level2Options.value[0].id
  } else {
    createForm.level2Mode = 'new'
    createForm.level2Id = undefined
  }
}

function setLevel1Mode(mode: 'existing' | 'new') {
  createForm.level1Mode = mode
  createForm.level2Id = undefined
  level2Options.value = []
  if (mode === 'new') {
    createForm.level1Id = undefined
    createForm.level1Name = ''
    createForm.level1Definition = ''
    createForm.level2Mode = 'new'
  } else {
    createForm.level1Name = ''
    createForm.level1Definition = ''
    createForm.level1Id = createForm.level1Id ?? level1Options.value[0]?.id
    if (!createForm.level1Id) return
    void loadLevel2Options(createForm.level1Id)
  }
}

function setLevel2Mode(mode: 'existing' | 'new') {
  createForm.level2Mode = mode
  if (mode === 'new') {
    createForm.level2Id = undefined
    createForm.level2Name = ''
    createForm.level2Definition = ''
  } else {
    createForm.level2Name = ''
    createForm.level2Definition = ''
    createForm.level2Id = createForm.level2Id ?? level2Options.value[0]?.id
  }
}

function nextCreateStep() {
  if (createStep.value === 0) {
    if (!createForm.projectId) return feedback.warning('请选择所属项目', { scope: 'scene-create-step' })
    if (createForm.level1Mode === 'existing' && !createForm.level1Id) {
      return feedback.warning('请选择一级分类', { scope: 'scene-create-step' })
    }
    if (createForm.level1Mode === 'new' && !createForm.level1Name.trim()) {
      return feedback.warning('请填写一级分类名称', { scope: 'scene-create-step' })
    }
  }
  if (createStep.value === 1) {
    if (createForm.level2Mode === 'existing' && !createForm.level2Id) {
      return feedback.warning('请选择二级分类', { scope: 'scene-create-step' })
    }
    if (createForm.level2Mode === 'new' && !createForm.level2Name.trim()) {
      return feedback.warning('请填写二级分类名称', { scope: 'scene-create-step' })
    }
    if (createForm.level2Mode === 'new' && !createForm.level2Definition.trim()) {
      return feedback.warning('请填写二级分类定义', { scope: 'scene-create-step' })
    }
  }
  createStep.value += 1
}

async function submitCreate() {
  await runOnce('scene-create-submit', async () => {
    if (createSubmitting.value) return
    if (!createForm.projectId || !createForm.level3Name.trim()) {
      feedback.warning('请补全三级分类名称', { scope: 'scene-create-submit' })
      return
    }
    if (splitKeywords(createForm.keywordsText).length === 0) {
      feedback.warning('请填写场景关键词', { scope: 'scene-create-submit' })
      return
    }
    createSubmitting.value = true
    try {
      const resp = await createSceneCategory({
        project_id: createForm.projectId,
        level_1:
          createForm.level1Mode === 'existing'
            ? { mode: 'existing', id: createForm.level1Id }
            : {
                mode: 'new',
                name: createForm.level1Name,
                definition: createForm.level1Definition,
              },
        level_2:
          createForm.level2Mode === 'existing'
            ? { mode: 'existing', id: createForm.level2Id }
            : {
                mode: 'new',
                name: createForm.level2Name,
                definition: createForm.level2Definition,
              },
        level_3_name: createForm.level3Name,
        level_3_definition: createForm.level3Definition,
        keywords: splitKeywords(createForm.keywordsText),
        area: createForm.area,
        remark: createForm.remark,
      })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-create-submit' })
        return
      }
      feedback.success('场景分类已新增', { scope: 'scene-create-submit' })
      emit('update:open', false)
      emit('created')
    } finally {
      createSubmitting.value = false
    }
  })
}

function splitKeywords(value: string): string[] {
  return value
    .replace(/，/g, ';')
    .replace(/,/g, ';')
    .split(';')
    .map((item) => item.trim())
    .filter(Boolean)
}
</script>

<template>
  <a-modal
    :open="open"
    width="900px"
    title="新增场景分类"
    wrap-class-name="scene-category-modal-wrap"
    :closable="!createSubmitting"
    :footer="null"
    :mask-closable="!createSubmitting"
    @update:open="emit('update:open', $event)"
  >
    <a-steps :current="createStep" size="small" class="wizard-steps">
      <a-step title="一级分类" description="创建并确定一级" />
      <a-step title="二级分类" description="在一级下创建二级" />
      <a-step title="三级与补充" description="完成三级及场景信息" />
    </a-steps>
    <div v-if="createStep === 0" class="wizard-panel">
      <a-form layout="vertical">
        <a-form-item class="scene-mode-field" label="一级分类录入方式" required>
          <a-radio-group
            :value="createForm.level1Mode"
            button-style="solid"
            class="scene-mode-switch"
            @change="setLevel1Mode($event.target.value)"
          >
            <a-radio-button value="existing">选择已有</a-radio-button>
            <a-radio-button value="new">新增一级分类</a-radio-button>
          </a-radio-group>
        </a-form-item>
        <div v-if="createForm.level1Mode === 'existing'" class="scene-modal-form-grid">
          <a-form-item label="一级分类" required>
            <a-select v-model:value="createForm.level1Id" placeholder="请选择已维护的一级分类">
              <a-select-option v-for="item in level1Options" :key="item.id" :value="item.id">
                {{ item.name }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="一级分类定义">
            <div class="scene-readonly-control">
              {{ selectedLevel1?.definition || '暂无定义' }}
            </div>
          </a-form-item>
        </div>
        <div v-else class="scene-modal-form-grid">
          <a-form-item label="一级分类名称" required>
            <a-input v-model:value="createForm.level1Name" placeholder="请输入一级分类名称" />
          </a-form-item>
          <a-form-item label="一级分类定义">
            <a-input v-model:value="createForm.level1Definition" placeholder="请输入一级分类定义" />
          </a-form-item>
        </div>
      </a-form>
    </div>
    <div v-else-if="createStep === 1" class="wizard-panel">
      <a-form layout="vertical">
        <div class="scene-modal-confirmed">
          <span class="scene-confirm-icon">i</span>
          <div class="scene-confirm-content">
            <div class="scene-confirm-title">级联：已确定一级分类</div>
            <div class="scene-confirm-detail">
              <strong>{{ selectedLevel1?.name || createForm.level1Name || '-' }}</strong>
              <i></i>
              <em>{{ selectedLevel1?.definition || createForm.level1Definition || '暂无定义' }}</em>
            </div>
          </div>
        </div>
        <a-form-item class="scene-mode-field" label="二级分类录入方式" required>
          <a-radio-group
            :value="createForm.level2Mode"
            button-style="solid"
            class="scene-mode-switch"
            @change="setLevel2Mode($event.target.value)"
          >
            <a-radio-button value="existing" :disabled="createForm.level1Mode === 'new'">
              选择已有
            </a-radio-button>
            <a-radio-button value="new">新增二级分类</a-radio-button>
          </a-radio-group>
        </a-form-item>
        <div v-if="createForm.level2Mode === 'existing'" class="scene-modal-form-grid">
          <a-form-item label="二级分类" required>
            <a-select v-model:value="createForm.level2Id" placeholder="请选择已维护的二级分类">
              <a-select-option v-for="item in level2Options" :key="item.id" :value="item.id">
                {{ item.name }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="二级分类定义">
            <div class="scene-readonly-control">
              {{ selectedLevel2?.definition || '暂无定义' }}
            </div>
          </a-form-item>
        </div>
        <div v-else class="scene-modal-form-grid">
          <a-form-item label="二级分类名称" required>
            <a-input v-model:value="createForm.level2Name" placeholder="请输入二级分类名称" />
          </a-form-item>
          <a-form-item label="二级分类定义" required>
            <a-input v-model:value="createForm.level2Definition" placeholder="请输入二级分类定义" />
          </a-form-item>
        </div>
      </a-form>
    </div>
    <div v-else class="wizard-panel">
      <a-form layout="vertical">
        <div class="scene-modal-confirmed">
          <span class="scene-confirm-icon">i</span>
          <div class="scene-confirm-content">
            <div class="scene-confirm-title">级联：已确定一级、二级分类</div>
            <div class="scene-confirm-detail">
              <strong>{{ selectedLevel1?.name || createForm.level1Name || '-' }}</strong>
              <i></i>
              <em>{{ selectedLevel1?.definition || createForm.level1Definition || '暂无定义' }}</em>
            </div>
            <div class="scene-confirm-detail">
              <strong>{{ selectedLevel2?.name || createForm.level2Name || '-' }}</strong>
              <i></i>
              <em>{{ selectedLevel2?.definition || createForm.level2Definition || '暂无定义' }}</em>
            </div>
          </div>
        </div>
        <div class="scene-modal-form-grid">
          <a-form-item label="三级分类名称" required>
            <a-input v-model:value="createForm.level3Name" placeholder="请输入三级分类名称" />
          </a-form-item>
          <a-form-item label="三级分类定义">
            <a-input v-model:value="createForm.level3Definition" placeholder="请输入三级分类定义" />
          </a-form-item>
          <a-form-item label="场景关键词" required>
            <a-input v-model:value="createForm.keywordsText" placeholder="用分号、逗号分隔" />
          </a-form-item>
          <a-form-item label="作用区域" required>
            <a-select v-model:value="createForm.area">
              <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
                {{ area }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item class="scene-modal-wide-field" label="备注">
            <a-textarea v-model:value="createForm.remark" :rows="2" />
          </a-form-item>
        </div>
      </a-form>
    </div>
    <div class="modal-footer-row">
      <a-button :disabled="createSubmitting" @click="emit('update:open', false)">取消</a-button>
      <a-button :disabled="createStep === 0 || createSubmitting" @click="createStep -= 1">
        上一步
      </a-button>
      <a-button v-if="createStep === 0" type="primary" @click="nextCreateStep">
        下一步（确定一级分类）
      </a-button>
      <a-button v-else-if="createStep === 1" type="primary" @click="nextCreateStep">
        下一步（确定二级分类）
      </a-button>
      <a-button v-else type="primary" :loading="createSubmitting" @click="submitCreate">
        完成（保存三级及场景信息）
      </a-button>
    </div>
  </a-modal>
</template>
