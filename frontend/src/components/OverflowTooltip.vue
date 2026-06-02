<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    content: string
    title?: string
    as?: string
    textClass?: string
    mouseEnterDelay?: number
  }>(),
  {
    as: 'span',
    textClass: '',
    mouseEnterDelay: 0.5,
  },
)

const textRef = ref<HTMLElement | null>(null)
const isOverflowing = ref(false)
let resizeObserver: ResizeObserver | null = null

function measureOverflow() {
  const element = textRef.value
  if (!element) {
    isOverflowing.value = false
    return
  }
  isOverflowing.value =
    element.scrollWidth > element.clientWidth + 1 || element.scrollHeight > element.clientHeight + 1
}

function scheduleMeasure() {
  void nextTick(measureOverflow)
}

onMounted(() => {
  scheduleMeasure()
  if (typeof ResizeObserver !== 'undefined' && textRef.value) {
    resizeObserver = new ResizeObserver(scheduleMeasure)
    resizeObserver.observe(textRef.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
})

watch(() => props.content, scheduleMeasure)
watch(() => props.textClass, scheduleMeasure)
</script>

<template>
  <a-tooltip :title="isOverflowing ? title || content : undefined" :mouse-enter-delay="mouseEnterDelay">
    <component :is="as" ref="textRef" :class="textClass">{{ content }}</component>
  </a-tooltip>
</template>
