<script setup lang="ts">
defineProps<{
  title: string
  summary: string
}>()
</script>

<template>
  <div class="scene-list-toolbar module-list-toolbar">
    <div class="scene-list-title module-list-title">
      <strong>{{ title }}</strong>
      <span>{{ summary }}</span>
    </div>
    <div class="module-list-actions">
      <slot name="actions" />
    </div>
  </div>
</template>
