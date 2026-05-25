import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import LoginPage from '../../src/pages/LoginPage.vue'
import * as authApi from '../../src/api/auth'

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: { next: '/information/projects' } }),
}))

vi.mock('../../src/api/auth', () => ({
  fetchLoginOptions: vi.fn(),
  loginUrl: vi.fn((roleCode: string, nextPath: string) => (
    `/api/auth/login?role_code=${roleCode}&next=${encodeURIComponent(nextPath)}`
  )),
  redirectToLogin: vi.fn(),
}))

const stubs = {
  'a-spin': { template: '<div><slot /></div>' },
  'a-button': { template: '<a><slot name="icon" /><slot /></a>' },
  CrownOutlined: { template: '<span />' },
  LoginOutlined: { template: '<span />' },
  TeamOutlined: { template: '<span />' },
  UserOutlined: { template: '<span />' },
}

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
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
    const wrapper = mount(LoginPage, { global: { stubs } })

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

    mount(LoginPage, { global: { stubs } })

    await flushPromises()

    expect(authApi.redirectToLogin).toHaveBeenCalledWith('', '/information/projects')
  })
})
