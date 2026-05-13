import { createRouter, createWebHistory } from 'vue-router'
import { hasMenu, loadSession } from '../session/sessionState'
import LoginPage from '../pages/LoginPage.vue'
import ModulePlaceholder from '../pages/ModulePlaceholder.vue'
import ProjectInformationPage from '../pages/ProjectInformationPage.vue'
import SceneInformationPage from '../pages/SceneInformationPage.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/information/projects' },
    {
      path: '/login',
      component: LoginPage,
      meta: { public: true },
    },
    {
      path: '/information/projects',
      component: ProjectInformationPage,
      meta: { menuCode: 'menu.information.projects' },
    },
    {
      path: '/information/scenes',
      component: SceneInformationPage,
      meta: { menuCode: 'menu.information.scenes' },
    },
    {
      path: '/annotation',
      component: ModulePlaceholder,
      meta: { menuCode: 'menu.annotation' },
      props: {
        title: '数据标注',
        subtitle: '后续模块占位。',
      },
    },
    {
      path: '/standard-library',
      component: ModulePlaceholder,
      meta: { menuCode: 'menu.standard_library' },
      props: {
        title: '标准规则库',
        subtitle: '后续模块占位。',
      },
    },
    {
      path: '/analysis',
      component: ModulePlaceholder,
      meta: { menuCode: 'menu.analysis' },
      props: {
        title: '统计分析',
        subtitle: '后续模块占位。',
      },
    },
  ],
})

function safeNextPath(value: unknown): string {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//')
    ? value
    : '/information/projects'
}

router.beforeEach(async (to) => {
  const snapshot = await loadSession()
  if (to.meta.public) {
    if (snapshot.authenticated) {
      return safeNextPath(to.query.next)
    }
    return true
  }
  if (!snapshot.authenticated) {
    return { path: '/login', query: { next: to.fullPath } }
  }
  const menuCode = typeof to.meta.menuCode === 'string' ? to.meta.menuCode : undefined
  if (menuCode && !hasMenu(menuCode)) {
    return '/information/projects'
  }
  return true
})
