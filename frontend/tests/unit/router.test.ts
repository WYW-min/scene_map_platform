import { describe, expect, it } from 'vitest'
import { router } from '../../src/router'

describe('router', () => {
  it('registers information project route', () => {
    const resolved = router.resolve('/information/projects')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/projects')
  })

  it('registers information scene route', () => {
    const resolved = router.resolve('/information/scenes')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/scenes')
  })

  it('registers standard rule library route', () => {
    const resolved = router.resolve('/standard-library')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/standard-library')
  })

  it('keeps information parent route as root redirect target', () => {
    const route = router.getRoutes().find((item) => item.path === '/')

    expect(route?.redirect).toBe('/information')
  })
})
