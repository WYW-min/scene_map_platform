<script setup lang="ts">
defineProps<{
  message?: string
}>()
</script>

<template>
  <span v-if="message" class="form-field-error" role="alert">
    {{ message }}
  </span>
</template>
