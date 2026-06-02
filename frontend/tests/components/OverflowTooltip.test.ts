import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import OverflowTooltip from '../../src/components/OverflowTooltip.vue'

const TooltipStub = {
  props: ['title', 'mouseEnterDelay'],
  template:
    '<div class="tooltip-stub" :data-title="title || \'\'" :data-delay="mouseEnterDelay"><slot /></div>',
}

function mountTooltip(content: string) {
  return mount(OverflowTooltip, {
    props: {
      content,
      textClass: 'overflow-text',
    },
    global: {
      stubs: {
        'a-tooltip': TooltipStub,
      },
    },
  })
}

function setElementSize(
  element: Element,
  sizes: { clientWidth: number; scrollWidth: number; clientHeight?: number; scrollHeight?: number },
) {
  Object.defineProperty(element, 'clientWidth', { configurable: true, value: sizes.clientWidth })
  Object.defineProperty(element, 'scrollWidth', { configurable: true, value: sizes.scrollWidth })
  Object.defineProperty(element, 'clientHeight', { configurable: true, value: sizes.clientHeight ?? 20 })
  Object.defineProperty(element, 'scrollHeight', { configurable: true, value: sizes.scrollHeight ?? 20 })
}

describe('OverflowTooltip', () => {
  it('keeps tooltip title empty when content fits', async () => {
    const wrapper = mountTooltip('短文本')
    setElementSize(wrapper.find('.overflow-text').element, { clientWidth: 120, scrollWidth: 80 })

    await wrapper.setProps({ content: '短文本内容' })
    await nextTick()

    expect(wrapper.find('.tooltip-stub').attributes('data-title')).toBe('')
  })

  it('uses content as tooltip title only when text overflows', async () => {
    const wrapper = mountTooltip('这是一段很长的文本')
    setElementSize(wrapper.find('.overflow-text').element, { clientWidth: 80, scrollWidth: 180 })

    await wrapper.setProps({ content: '这是一段很长的文本内容' })
    await nextTick()

    expect(wrapper.find('.tooltip-stub').attributes('data-title')).toBe('这是一段很长的文本内容')
    expect(wrapper.find('.tooltip-stub').attributes('data-delay')).toBe('0.5')
  })

  it('can use a custom tooltip title while rendering shorter content', async () => {
    const wrapper = mount(OverflowTooltip, {
      props: {
        content: '展示名',
        title: 'source_field_name',
        textClass: 'overflow-text',
      },
      global: {
        stubs: {
          'a-tooltip': TooltipStub,
        },
      },
    })
    setElementSize(wrapper.find('.overflow-text').element, { clientWidth: 40, scrollWidth: 100 })

    await wrapper.setProps({ content: '展示名称' })
    await nextTick()

    expect(wrapper.find('.tooltip-stub').attributes('data-title')).toBe('source_field_name')
    expect(wrapper.text()).toContain('展示名称')
  })
})
