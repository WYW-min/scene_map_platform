<script setup lang="ts">
import { computed, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import { BellOutlined, LogoutOutlined, UserOutlined } from '@ant-design/icons-vue'
import AppTopBrand from './components/AppTopBrand.vue'
import {
  currentRoleName,
  currentUserName,
  hasMenu,
  logout,
  sessionSnapshot,
} from './session/sessionState'
import {
  currentProject,
  currentProjectId,
  loadProjectContext,
  projectContextLoading,
  projectOptions,
  setCurrentProjectId,
} from './session/projectContext'

const route = useRoute()
const router = useRouter()

const navItems = [
  {
    key: 'annotation',
    label: '数据标注',
    path: '/annotation',
    match: '/annotation',
    menuCode: 'menu.annotation',
  },
  {
    key: 'standard',
    label: '标准规则库',
    path: '/standard-library',
    match: '/standard-library',
    menuCode: 'menu.standard_library',
  },
  {
    key: 'config',
    label: '信息配置',
    path: '/information',
    match: '/information',
    menuCode: 'menu.information',
  },
  {
    key: 'analysis',
    label: '统计分析',
    path: '/analysis',
    match: '/analysis',
    menuCode: 'menu.analysis',
  },
]

const informationTabs = [
  {
    key: 'projects',
    label: '项目信息',
    path: '/information/projects',
    menuCode: 'menu.information.projects',
  },
  {
    key: 'scenes',
    label: '场景信息',
    path: '/information/scenes',
    menuCode: 'menu.information.scenes',
  },
]

const authenticated = computed(() => sessionSnapshot.value.authenticated)
const visibleNavItems = computed(() => navItems.filter((item) => hasMenu(item.menuCode)))
const visibleInformationTabs = computed(() =>
  informationTabs.filter((item) => hasMenu(item.menuCode)),
)
const showInformationTabs = computed(() => route.path.startsWith('/information'))
const projectScopedRoutePrefixes = ['/information/scenes', '/standard-library']
const showProjectContextSelector = computed(() =>
  projectScopedRoutePrefixes.some((prefix) => route.path.startsWith(prefix)),
)
const selectedProjectId = computed({
  get: () => currentProjectId.value,
  set: (value?: number) => setCurrentProjectId(value),
})

watch(
  () => [authenticated.value, showProjectContextSelector.value],
  async ([isAuthenticated, shouldShow]) => {
    if (isAuthenticated && shouldShow) {
      await loadProjectContext()
    }
  },
  { immediate: true },
)

async function handleLogout() {
  await logout()
  await router.push({ path: '/login', query: { next: route.fullPath } })
}
</script>

<template>
  <div class="scene-map-app">
    <header v-if="authenticated" class="topbar">
      <AppTopBrand />
      <nav class="top-nav" aria-label="主导航">
        <button
          v-for="item in visibleNavItems"
          :key="item.key"
          class="nav-link"
          :aria-selected="route.path.startsWith(item.match)"
          type="button"
          @click="router.push(item.path)"
        >
          {{ item.label }}
        </button>
      </nav>
      <div class="topbar-right">
        <div v-if="showProjectContextSelector" class="topbar-project-context">
          <span class="topbar-project-label">当前项目</span>
          <a-select
            v-model:value="selectedProjectId"
            class="topbar-project-select"
            :loading="projectContextLoading"
            option-filter-prop="children"
            placeholder="请选择项目"
            show-search
          >
            <a-select-option v-for="project in projectOptions" :key="project.id" :value="project.id">
              <span class="topbar-project-option">
                <span>{{ project.name }}</span>
                <em v-if="project.project_code">（{{ project.project_code }}）</em>
              </span>
            </a-select-option>
          </a-select>
          <em v-if="currentProject?.owner_name" class="topbar-project-owner">
            负责人：{{ currentProject.owner_name }}
          </em>
        </div>
        <div class="topbar-user-actions">
          <button class="topbar-action" type="button">
            <BellOutlined />
            <span>通知</span>
          </button>
          <button class="topbar-action user-action" type="button">
            <UserOutlined />
            <span>{{ currentUserName }}</span>
            <em v-if="currentRoleName">{{ currentRoleName }}</em>
          </button>
          <button class="topbar-action" type="button" @click="handleLogout">
            <LogoutOutlined />
            <span>退出</span>
          </button>
        </div>
      </div>
    </header>
    <div v-if="authenticated && showInformationTabs" class="subnav">
      <button
        v-for="item in visibleInformationTabs"
        :key="item.key"
        class="subnav-link"
        :aria-selected="route.path === item.path"
        type="button"
        @click="router.push(item.path)"
      >
        {{ item.label }}
      </button>
    </div>
    <main :class="authenticated ? 'app-main' : 'login-main'">
      <RouterView />
    </main>
  </div>
</template>
