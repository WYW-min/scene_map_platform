import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../../src/App.vue'

const authMock = vi.hoisted(() => ({
  fetchLoginOptions: vi.fn(),
  logout: vi.fn(),
  redirectToMockLogin: vi.fn(),
  redirectToLogin: vi.fn(),
}))

const modalMock = vi.hoisted(() => ({
  confirm: vi.fn(),
}))

const routeMock = vi.hoisted(() => ({
  path: '/annotation/batches',
  fullPath: '/annotation/batches',
}))

const routerMock = vi.hoisted(() => ({
  push: vi.fn(),
}))

const projectContextMock = vi.hoisted(() => ({
  loadProjectContext: vi.fn(),
  setCurrentProjectId: vi.fn(),
}))

vi.mock('../../src/api/auth', () => ({
  fetchLoginOptions: authMock.fetchLoginOptions,
  logout: authMock.logout,
  redirectToMockLogin: authMock.redirectToMockLogin,
  redirectToLogin: authMock.redirectToLogin,
}))

vi.mock('ant-design-vue', () => ({
  Modal: {
    confirm: modalMock.confirm,
  },
}))

vi.mock('vue-router', () => ({
  RouterView: { template: '<div class="router-view-stub" />' },
  useRoute: () => routeMock,
  useRouter: () => routerMock,
}))

vi.mock('../../src/session/sessionState', async () => {
  const { ref } = await import('vue')
  return {
    currentRoleName: ref('运营人员'),
    currentUserName: ref('测试用户'),
    hasMenu: vi.fn(() => true),
    sessionSnapshot: ref({
      authenticated: true,
      session: {
        user: { uid: 'mock-user', display_name: '测试用户' },
        roles: [{ code: 'operator', name: '运营人员' }],
        menus: [],
      },
    }),
  }
})

vi.mock('../../src/session/projectContext', async () => {
  const { ref } = await import('vue')
  return {
    currentProject: ref({
      id: 1,
      name: '测试项目',
      project_code: 'PRJ-20260602-0001',
      owner_name: '项目负责人',
    }),
    currentProjectId: ref(1),
    loadProjectContext: projectContextMock.loadProjectContext,
    projectContextLoading: ref(false),
    projectOptions: ref([
      {
        id: 1,
        name: '测试项目',
        project_code: 'PRJ-20260602-0001',
        owner_name: '项目负责人',
      },
    ]),
    setCurrentProjectId: projectContextMock.setCurrentProjectId,
  }
})

const stubs = {
  'a-config-provider': { template: '<div><slot /></div>' },
  'a-tooltip': { template: '<span><slot /></span>' },
  'a-select': { template: '<select><slot /></select>' },
  'a-select-option': { template: '<option><slot /></option>' },
  'a-spin': { template: '<span class="spin-stub">loading</span>' },
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((resolver) => {
    resolve = resolver
  })
  return { promise, resolve }
}

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    routeMock.path = '/annotation/batches'
    routeMock.fullPath = '/annotation/batches'
    authMock.fetchLoginOptions.mockResolvedValue({ provider: 'unified', roles: [] })
    projectContextMock.loadProjectContext.mockResolvedValue(undefined)
  })

  it('confirms before unified logout and shows exiting feedback after confirmation', async () => {
    const logoutResult = deferred({ authenticated: false, session: null })
    authMock.logout.mockReturnValue(logoutResult.promise)
    const wrapper = mount(App, { global: { stubs } })
    await flushPromises()

    const logoutButton = wrapper.findAll('button').find((button) => button.text().includes('退出'))
    await logoutButton?.trigger('click')

    expect(modalMock.confirm).toHaveBeenCalledTimes(1)
    expect(modalMock.confirm.mock.calls[0][0].content).toBeUndefined()
    expect(authMock.logout).not.toHaveBeenCalled()

    const confirmOptions = modalMock.confirm.mock.calls[0][0]
    const okPromise = confirmOptions.onOk()
    await nextTick()

    expect(authMock.logout).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('正在退出中，请稍候...')
    expect(logoutButton?.attributes('disabled')).toBeDefined()

    logoutResult.resolve({ authenticated: false, session: null })
    await okPromise

    expect(authMock.redirectToLogin).toHaveBeenCalledWith('', '/annotation/batches')
    expect(authMock.redirectToMockLogin).not.toHaveBeenCalled()
  })

  it('returns to mock login selector after mock logout', async () => {
    authMock.fetchLoginOptions.mockResolvedValue({
      provider: 'mock',
      roles: [{ role_code: 'general', role_name: '通用角色', description: '查看类用户' }],
    })
    authMock.logout.mockResolvedValue({ authenticated: false, session: null })
    const wrapper = mount(App, { global: { stubs } })
    await flushPromises()

    const logoutButton = wrapper.findAll('button').find((button) => button.text().includes('退出'))
    await logoutButton?.trigger('click')
    await modalMock.confirm.mock.calls[0][0].onOk()

    expect(authMock.redirectToMockLogin).toHaveBeenCalledWith('/annotation/batches')
    expect(authMock.redirectToLogin).not.toHaveBeenCalled()
  })
})
