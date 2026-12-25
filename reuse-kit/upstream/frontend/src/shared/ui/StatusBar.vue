<script setup lang="ts">
import { computed } from 'vue'

export interface StatusSegment {
  label: string
  value: number
  tone: 'success' | 'danger' | 'info' | 'neutral'
}

const props = defineProps<{ segments: StatusSegment[]; unit?: string }>()

const total = computed(() => props.segments.reduce((sum, item) => sum + item.value, 0))
// 读屏软件读到完整分布，而不是几段无意义的色块。
const summary = computed(() =>
  props.segments.map((item) => `${item.label} ${item.value} ${props.unit ?? ''}`.trim()).join('，'),
)
</script>

<template>
  <div class="status-bar">
    <span class="status-bar__track" role="img" :aria-label="summary">
      <template v-for="item in segments" :key="item.label">
        <span
          v-if="item.value"
          class="status-bar__segment"
          :class="`status-bar__segment--${item.tone}`"
          :style="{ flexGrow: item.value }"
        ></span>
      </template>
      <span
        v-if="!total"
        class="status-bar__segment status-bar__segment--neutral"
        style="flex-grow: 1"
      ></span>
    </span>
    <ul class="status-bar__legend" aria-hidden="true">
      <li v-for="item in segments" :key="item.label" :class="{ 'is-zero': !item.value }">
        <span class="status-bar__dot" :class="`status-bar__segment--${item.tone}`"></span
        >{{ item.label }}
        <strong>{{ item.value }}</strong>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.status-bar {
  display: grid;
  gap: 7px;
}
.status-bar__track {
  display: flex;
  gap: 2px;
  overflow: hidden;
  height: 8px;
  border-radius: 8px;
}
.status-bar__segment {
  min-width: 6px;
  border-radius: 2px;
}
.status-bar__segment--success {
  background: #45b48a;
}
.status-bar__segment--danger {
  background: #e0798a;
}
.status-bar__segment--info {
  background: #7b8cf2;
}
.status-bar__segment--neutral {
  background: #dfe4ef;
}
.status-bar__legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin: 0;
  padding: 0;
  color: var(--color-muted);
  font-size: 12px;
  list-style: none;
}
.status-bar__legend li {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.status-bar__legend strong {
  color: var(--color-ink-soft);
  font-variant-numeric: tabular-nums;
}
.status-bar__legend .is-zero {
  opacity: 0.55;
}
.status-bar__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
</style>
