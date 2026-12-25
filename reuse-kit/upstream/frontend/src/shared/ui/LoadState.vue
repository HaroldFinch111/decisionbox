<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { RotateCw } from '@lucide/vue'

const props = defineProps<{ loading: boolean; error: string }>()
defineEmits<{ retry: [] }>()

// 加载超过 200 毫秒才显示骨架，快速加载时不闪一下骨架再变成内容；占位高度始终保留。
const slow = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
watch(
  () => props.loading,
  (loading) => {
    clearTimeout(timer)
    slow.value = false
    if (loading) timer = setTimeout(() => (slow.value = true), 200)
  },
  { immediate: true },
)
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div v-if="loading" class="load-state" :class="{ 'load-state--slow': slow }" role="status">
    <span class="load-state__bar" aria-hidden="true"></span>
    <span class="load-state__bar load-state__bar--short" aria-hidden="true"></span>
    <span class="visually-hidden">正在加载</span>
  </div>
  <div v-else-if="error" class="load-state load-state--error" role="alert">
    <p>{{ error }}</p>
    <button type="button" class="load-state__retry" @click="$emit('retry')">
      <RotateCw :size="14" aria-hidden="true" />重新加载
    </button>
  </div>
  <slot v-else />
</template>

<style scoped>
.load-state {
  display: grid;
  gap: 10px;
  padding: 6px 0;
}
.load-state__bar {
  height: 14px;
  border-radius: 7px;
  background: linear-gradient(
    90deg,
    rgb(225 230 244 / 70%),
    rgb(240 243 250 / 70%),
    rgb(225 230 244 / 70%)
  );
}
.load-state__bar--short {
  width: 60%;
}
/* 骨架先保持透明，加载变慢后再柔和地出现。 */
.load-state__bar {
  opacity: 0;
  transition: opacity 0.2s ease;
}
.load-state--slow .load-state__bar {
  opacity: 1;
}
.load-state--error {
  justify-items: start;
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--color-danger-soft);
  color: var(--color-danger);
  font-size: 13px;
}
.load-state__retry {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 11px;
  border: 1px solid #f3d3d9;
  border-radius: 8px;
  background: white;
  color: var(--color-danger);
  font-size: 12px;
  font-weight: 750;
}
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
