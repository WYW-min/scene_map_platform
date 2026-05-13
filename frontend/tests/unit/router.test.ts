import { describe, expect, it } from 'vitest'
import { router } from '../../src/router'

describe('router', () => {
  it('registers information scene route', () => {
    const resolved = router.resolve('/information/scenes')

    expect(resolved.matched).toHaveLength(1)
    expect(resolved.path).toBe('/information/scenes')
  })

  it('keeps information projects as root redirect target', () => {
    const route = router.getRoutes().find((item) => item.path === '/')

    expect(route?.redirect).toBe('/information/projects')
  })
})
