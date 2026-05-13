<script setup lang="ts">
import { computed } from 'vue'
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
    path: '/information/projects',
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
        <button class="topbar-action" type="button">
          <BellOutlined />
          <span>通知</span>
        </button>
        <button class="topbar-action" type="button">
          <UserOutlined />
          <span>{{ currentUserName }}</span>
          <em v-if="currentRoleName">{{ currentRoleName }}</em>
        </button>
        <button class="topbar-action" type="button" @click="handleLogout">
          <LogoutOutlined />
          <span>退出</span>
        </button>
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
