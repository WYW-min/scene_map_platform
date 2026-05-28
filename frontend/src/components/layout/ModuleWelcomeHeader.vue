<script setup lang="ts">
withDefaults(
  defineProps<{
    userName: string
    dateText: string
    message?: string
  }>(),
  {
    message: '今日任务与核心数据已为您准备就绪。',
  },
)
</script>

<template>
  <section class="module-welcome-header">
    <h1><span>{{ userName }}</span> 您好，欢迎回来。</h1>
    <p>今天是{{ dateText }}，{{ message }}</p>
  </section>
</template>
