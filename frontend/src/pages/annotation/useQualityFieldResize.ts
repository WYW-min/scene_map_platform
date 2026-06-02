import { computed, onBeforeUnmount, ref } from 'vue'

const QUALITY_FIELD_LABEL_DEFAULT_WIDTH = 132
const QUALITY_FIELD_LABEL_MIN_WIDTH = 78
const QUALITY_FIELD_LABEL_MAX_WIDTH = 220

export function useQualityFieldResize() {
  const qualityFieldLabelWidth = ref(QUALITY_FIELD_LABEL_DEFAULT_WIDTH)
  const qualityFieldGridStyle = computed(() => ({
    '--annotation-quality-field-label-width': `${qualityFieldLabelWidth.value}px`,
  }))

  let stopQualityFieldResize: (() => void) | null = null

  function clampQualityFieldLabelWidth(value: number) {
    return Math.min(QUALITY_FIELD_LABEL_MAX_WIDTH, Math.max(QUALITY_FIELD_LABEL_MIN_WIDTH, value))
  }

  function resetQualityFieldLabelWidth() {
    qualityFieldLabelWidth.value = QUALITY_FIELD_LABEL_DEFAULT_WIDTH
  }

  function beginQualityFieldResize(event: PointerEvent) {
    const startX = event.clientX
    const startWidth = qualityFieldLabelWidth.value
    event.preventDefault()

    stopQualityFieldResize?.()

    const handlePointerMove = (moveEvent: PointerEvent) => {
      moveEvent.preventDefault()
      qualityFieldLabelWidth.value = clampQualityFieldLabelWidth(startWidth + moveEvent.clientX - startX)
    }
    const handlePointerUp = () => {
      stopQualityFieldResize?.()
    }

    window.addEventListener('pointermove', handlePointerMove)
    window.addEventListener('pointerup', handlePointerUp, { once: true })
    stopQualityFieldResize = () => {
      window.removeEventListener('pointermove', handlePointerMove)
      window.removeEventListener('pointerup', handlePointerUp)
      stopQualityFieldResize = null
    }
  }

  function handleQualityFieldResizeKeydown(event: KeyboardEvent) {
    if (event.key === 'ArrowLeft') {
      event.preventDefault()
      qualityFieldLabelWidth.value = clampQualityFieldLabelWidth(qualityFieldLabelWidth.value - 8)
    }
    if (event.key === 'ArrowRight') {
      event.preventDefault()
      qualityFieldLabelWidth.value = clampQualityFieldLabelWidth(qualityFieldLabelWidth.value + 8)
    }
    if (event.key === 'Home') {
      event.preventDefault()
      qualityFieldLabelWidth.value = QUALITY_FIELD_LABEL_MIN_WIDTH
    }
    if (event.key === 'End') {
      event.preventDefault()
      qualityFieldLabelWidth.value = QUALITY_FIELD_LABEL_MAX_WIDTH
    }
  }

  onBeforeUnmount(() => {
    stopQualityFieldResize?.()
  })

  return {
    qualityFieldGridStyle,
    resetQualityFieldLabelWidth,
    beginQualityFieldResize,
    handleQualityFieldResizeKeydown,
  }
}
