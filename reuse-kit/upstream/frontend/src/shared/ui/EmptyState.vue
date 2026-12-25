<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{ icon: Component; title: string; description?: string }>()
</script>

<template>
  <div class="empty-state">
    <span class="empty-state__icon"
      ><component :is="icon" :size="22" :stroke-width="1.8" aria-hidden="true"
    /></span>
    <p class="empty-state__title">{{ title }}</p>
    <p v-if="description" class="empty-state__description">{{ description }}</p>
    <div v-if="$slots.default" class="empty-state__action"><slot /></div>
  </div>
</template>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 26px 16px 22px;
  border: 1px dashed #dde3f2;
  border-radius: 14px;
  background: var(--surface-inset);
  text-align: center;
}
.empty-state__icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  margin-bottom: 12px;
  border-radius: 13px;
  background: var(--tint-blue-bg);
  color: var(--tint-blue);
}
.empty-state__title {
  font-size: 14px;
  font-weight: 800;
}
.empty-state__description {
  max-width: 340px;
  margin-top: 5px;
  color: var(--color-muted);
  font-size: 12px;
  line-height: 1.7;
}
.empty-state__action {
  margin-top: 14px;
}
</style>
