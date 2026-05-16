import { describe, expect, it } from 'vitest'
import { router } from '../../src/router'

describe('router', () => {
  it('registers information project route', () => {
    const resolved = router.resolve('/information/projects')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/projects')
  })

  it('keeps information parent route as root redirect target', () => {
    const route = router.getRoutes().find((item) => item.path === '/')

    expect(route?.redirect).toBe('/information')
  })
})
