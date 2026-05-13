<script setup lang="ts">
defineProps<{
  title: string
  subtitle: string
}>()
</script>

<template>
  <section class="page-shell">
    <div class="page-head">
      <div>
        <h1 class="page-title">{{ title }}</h1>
        <p class="page-subtitle">{{ subtitle }}</p>
      </div>
    </div>
    <div class="placeholder-panel">
      <div class="placeholder-title">工程骨架已就位</div>
      <div class="placeholder-copy">
        这里仅保留模块占位。后续会按开发设计文档优先落地「信息配置 / 项目信息」。
      </div>
    </div>
  </section>
</template>
