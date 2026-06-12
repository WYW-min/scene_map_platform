import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import MockLoginPage from '../../src/pages/MockLoginPage.vue'
import * as authApi from '../../src/api/auth'

const routeMock = vi.hoisted(() => ({
  query: { next: '/information/projects' } as Record<string, string>,
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeMock,
}))

vi.mock('../../src/api/auth', () => ({
  fetchLoginOptions: vi.fn(),
  redirectToLogin: vi.fn(),
}))

const stubs = {
  'a-spin': { props: ['spinning'], template: '<div><slot /></div>' },
  CrownOutlined: { template: '<span />' },
  LoginOutlined: { template: '<span />' },
  TeamOutlined: { template: '<span />' },
  UserOutlined: { template: '<span />' },
}

describe('MockLoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    routeMock.query = { next: '/information/projects' }
    vi.mocked(authApi.fetchLoginOptions).mockResolvedValue({
      provider: 'mock',
      roles: [
        { role_code: 'general', role_name: '通用角色', description: '查看类用户' },
        { role_code: 'operator', role_name: '运营人员', description: '日常配置' },
        { role_code: 'admin', role_name: '管理员', description: '高风险操作' },
      ],
    })
  })

  it('renders mock login role choices', async () => {
    const wrapper = mount(MockLoginPage, { global: { stubs } })

    await flushPromises()

    expect(wrapper.text()).toContain('通用角色')
    expect(wrapper.text()).toContain('运营人员')
    expect(wrapper.text()).toContain('管理员')
  })

  it('redirects unified auth users to auth center directly', async () => {
    vi.mocked(authApi.fetchLoginOptions).mockResolvedValue({
      provider: 'unified',
      roles: [],
    })

    mount(MockLoginPage, { global: { stubs } })

    await flushPromises()

    expect(authApi.redirectToLogin).toHaveBeenCalledWith('', '/information/projects')
  })
})
