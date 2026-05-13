import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AppTopBrand from '../../src/components/AppTopBrand.vue'

describe('AppTopBrand', () => {
  it('renders the product brand used by the shell', () => {
    const wrapper = mount(AppTopBrand)

    expect(wrapper.find('.brand-mark').exists()).toBe(true)
    expect(wrapper.text()).toContain('标注平台')
  })
})
