import { afterEach, describe, expect, it, vi } from 'vitest'

async function loadFreshRouter() {
  vi.resetModules()
  return import('../../src/router')
}

afterEach(() => {
  vi.doUnmock('../../src/api/auth')
  vi.doUnmock('../../src/session/sessionState')
})

describe('router', () => {
  it('registers information project route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/information/projects')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/projects')
  })

  it('registers information scene route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/information/scenes')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/scenes')
  })

  it('registers standard rule library route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/standard-library')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/standard-library')
  })

  it('registers annotation parent route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/annotation')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/annotation')
  })

  it('registers annotation overview route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/annotation/overview')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/annotation/overview')
  })

  it('registers annotation management route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/annotation/batches')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/annotation/batches')
  })

  it('registers annotation batch detail route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/annotation/batches/12')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/annotation/batches/12')
    expect(resolved.params.batchId).toBe('12')
  })

  it('registers mock login route', async () => {
    const { router } = await loadFreshRouter()
    const resolved = router.resolve('/mock-login')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/mock-login')
  })

  it('keeps information parent route as root redirect target', async () => {
    const { router } = await loadFreshRouter()
    const route = router.getRoutes().find((item) => item.path === '/')

    expect(route?.redirect).toBe('/information')
  })

  it('redirects unauthenticated unified auth users to auth center entry', async () => {
    const redirectToLogin = vi.fn()
    vi.doMock('../../src/api/auth', () => ({
      fetchLoginOptions: vi.fn().mockResolvedValue({ provider: 'unified', roles: [] }),
      loginUrl: vi.fn(),
      redirectToLogin,
    }))
    vi.doMock('../../src/session/sessionState', () => ({
      hasMenu: vi.fn(),
      loadSession: vi.fn().mockResolvedValue({ authenticated: false, session: null }),
    }))
    const { router } = await loadFreshRouter()

    await router.push('/standard-library')

    expect(redirectToLogin).toHaveBeenCalledWith('', '/standard-library')
  })

  it('redirects unauthenticated mock auth users to the mock login selector', async () => {
    vi.doMock('../../src/api/auth', () => ({
      fetchLoginOptions: vi.fn().mockResolvedValue({
        provider: 'mock',
        roles: [{ role_code: 'general', role_name: '通用角色', description: '查看类用户' }],
      }),
      loginUrl: vi.fn(),
      redirectToLogin: vi.fn(),
    }))
    vi.doMock('../../src/session/sessionState', () => ({
      hasMenu: vi.fn(),
      loadSession: vi.fn().mockResolvedValue({ authenticated: false, session: null }),
    }))
    const { router } = await loadFreshRouter()

    await router.push('/standard-library')

    expect(router.currentRoute.value.path).toBe('/mock-login')
    expect(router.currentRoute.value.query.next).toBe('/standard-library')
  })
})
