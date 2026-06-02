import { createRouter, createWebHistory } from 'vue-router'
import { fetchLoginOptions, redirectToLogin, type LoginOptions } from '../api/auth'
import { hasMenu, loadSession } from '../session/sessionState'
import LoginPage from '../pages/LoginPage.vue'
import ModulePlaceholder from '../pages/ModulePlaceholder.vue'
import ProjectInformationPage from '../pages/ProjectInformationPage.vue'
import SceneInformationPage from '../pages/SceneInformationPage.vue'
import StandardRulePage from '../pages/StandardRulePage.vue'
import AnnotationPage from '../pages/AnnotationPage.vue'
import AnnotationBatchDetailPage from '../pages/AnnotationBatchDetailPage.vue'

const DEFAULT_ENTRY_PATH = '/information'

let loginOptionsPromise: Promise<LoginOptions> | null = null

const informationRouteCandidates = [
  { path: '/information/projects', menuCode: 'menu.information.projects' },
  { path: '/information/scenes', menuCode: 'menu.information.scenes' },
]

const annotationRouteCandidates = [
  { path: '/annotation/overview', menuCode: 'menu.annotation.overview' },
  { path: '/annotation/batches', menuCode: 'menu.annotation.management' },
]

const appRouteCandidates = [
  ...informationRouteCandidates,
  ...annotationRouteCandidates,
  { path: '/standard-library', menuCode: 'menu.standard_library' },
  { path: '/analysis', menuCode: 'menu.analysis' },
]

function firstAllowedPath(candidates: typeof appRouteCandidates): string | undefined {
  return candidates.find((item) => hasMenu(item.menuCode))?.path
}

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: DEFAULT_ENTRY_PATH },
    {
      path: '/login',
      component: LoginPage,
      meta: { public: true },
    },
    {
      path: '/information',
      component: ModulePlaceholder,
      meta: { menuCode: 'menu.information' },
      props: {
        title: '信息配置',
        subtitle: '请选择信息配置子模块。',
      },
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
        subtitle: '请选择数据标注子模块。',
      },
    },
    {
      path: '/annotation/overview',
      component: AnnotationPage,
      meta: { menuCode: 'menu.annotation.overview' },
      props: { mode: 'overview' },
    },
    {
      path: '/annotation/batches',
      component: AnnotationPage,
      meta: { menuCode: 'menu.annotation.management' },
      props: { mode: 'management' },
    },
    {
      path: '/annotation/batches/:batchId',
      component: AnnotationBatchDetailPage,
      meta: { menuCode: 'menu.annotation.management' },
    },
    {
      path: '/standard-library',
      component: StandardRulePage,
      meta: { menuCode: 'menu.standard_library' },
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
    : DEFAULT_ENTRY_PATH
}

async function shouldUseUnifiedAuthEntry(): Promise<boolean> {
  loginOptionsPromise ??= fetchLoginOptions().catch((error) => {
    loginOptionsPromise = null
    throw error
  })
  const options = await loginOptionsPromise
  return options.provider === 'unified'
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
    let useUnifiedAuthEntry = false
    try {
      useUnifiedAuthEntry = await shouldUseUnifiedAuthEntry()
    } catch {
      useUnifiedAuthEntry = false
    }
    if (useUnifiedAuthEntry) {
      redirectToLogin('', to.fullPath)
      return false
    }
    return { path: '/login', query: { next: to.fullPath } }
  }
  if (to.path === '/information') {
    const fallback = firstAllowedPath(informationRouteCandidates) ?? firstAllowedPath(appRouteCandidates)
    if (fallback && fallback !== to.path) return fallback
  }
  if (to.path === '/annotation') {
    const fallback = firstAllowedPath(annotationRouteCandidates) ?? firstAllowedPath(appRouteCandidates)
    if (fallback && fallback !== to.path) return fallback
  }
  const menuCode = typeof to.meta.menuCode === 'string' ? to.meta.menuCode : undefined
  if (menuCode && !hasMenu(menuCode)) {
    const fallback = firstAllowedPath(appRouteCandidates)
    if (fallback && fallback !== to.path) return fallback
    return false
  }
  return true
})
