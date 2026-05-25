<script setup lang="ts">
withDefaults(defineProps<{
  description: string
  compact?: boolean
}>(), {
  compact: false,
})
</script>

<template>
  <div class="module-empty-state" :class="{ compact }">
    {{ description }}
  </div>
</template>
