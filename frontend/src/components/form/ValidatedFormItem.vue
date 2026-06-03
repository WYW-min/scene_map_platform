<script setup lang="ts">
import FieldError from './FieldError.vue'

defineProps<{
  label?: string
  required?: boolean
  error?: string
}>()
</script>

<template>
  <a-form-item
    :label="label"
    :required="required"
    :validate-status="error ? 'error' : undefined"
  >
    <slot />
    <FieldError :message="error" />
  </a-form-item>
</template>
