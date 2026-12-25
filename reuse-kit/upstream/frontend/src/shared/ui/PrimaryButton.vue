<script setup lang="ts">
import { LoaderCircle } from '@lucide/vue'
withDefaults(defineProps<{ loading?: boolean; disabled?: boolean; type?: 'button' | 'submit' }>(), {
  type: 'button',
})
</script>

<template>
  <button class="primary-button" :type="type" :disabled="loading || disabled" :aria-busy="loading">
    <LoaderCircle v-if="loading" class="primary-button__spinner" :size="20" aria-hidden="true" />
    <slot />
  </button>
</template>

<style scoped>
.primary-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 52px;
  width: 100%;
  padding: 12px 20px;
  border: 0;
  border-radius: 12px;
  /* 蓝紫渐变与柔光，与登录页主标题的渐变文字呼应。 */
  background: linear-gradient(135deg, #6474f2 0%, #5163e6 55%, #6a5ff0 100%);
  color: white;
  font-weight: 700;
  font-size: 16px;
  letter-spacing: 2px;
  cursor: pointer;
  box-shadow:
    0 12px 24px -12px rgb(83 103 233 / 70%),
    inset 0 1px 0 rgb(255 255 255 / 18%);
  transition:
    filter 0.18s,
    transform 0.18s,
    box-shadow 0.18s;
}
.primary-button:hover:not(:disabled) {
  filter: brightness(1.06);
  transform: translateY(-1px);
  box-shadow:
    0 16px 28px -12px rgb(83 103 233 / 80%),
    inset 0 1px 0 rgb(255 255 255 / 18%);
}
.primary-button:active:not(:disabled) {
  transform: translateY(1px);
}
.primary-button:disabled {
  cursor: not-allowed;
  opacity: 0.75;
}
.primary-button[aria-busy='true'] {
  cursor: wait;
}
.primary-button__spinner {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: reduce) {
  .primary-button__spinner {
    animation: none;
  }
}
</style>
