<script setup lang="ts">
export type BadgeTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral'
defineProps<{ tone: BadgeTone; label: string }>()
</script>

<template>
  <span class="badge" :class="`badge--${tone}`">{{ label }}</span>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 9px;
  border-radius: 7px;
  font-size: 12px;
  font-weight: 750;
  line-height: 1.6;
  white-space: nowrap;
}
.badge--success {
  background: var(--color-success-soft);
  color: #23825f;
}
.badge--warning {
  background: var(--color-warning-soft);
  color: #a3631d;
}
.badge--danger {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}
.badge--info {
  background: var(--color-primary-soft);
  color: #4f63e4;
}
.badge--neutral {
  background: #f2f4f8;
  color: #66748c;
}
</style>
