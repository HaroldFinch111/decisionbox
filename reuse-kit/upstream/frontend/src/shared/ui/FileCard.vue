<script setup lang="ts">
import { computed } from 'vue'
import { X } from '@lucide/vue'
import { badgeOf, toneOf } from '../files/fileKinds'

/**
 * 文件卡片（方案甲，用户 2026-11-16 选定）：类型色块 + 文件名 + 一句摘要。
 * state：uploading 上传中、ready 正常、truncated 内容过长已截断（黄）、error 无法使用（红）。
 * 智能答疑、工程助手与论坛共用。
 */
const props = defineProps<{
  name: string
  summary?: string
  state?: 'uploading' | 'ready' | 'truncated' | 'error'
  /** 0–100，上传中显示。 */
  progress?: number
  removable?: boolean
  /** 可点击打开（预览或下载）。 */
  clickable?: boolean
}>()
const emit = defineEmits<{ remove: []; open: [] }>()
const tone = computed(() => toneOf(props.name))
const badge = computed(() => badgeOf(props.name))
const label = computed(() => {
  if (props.state === 'uploading')
    return props.progress != null ? `上传中 ${Math.round(props.progress)}%` : '上传中…'
  return props.summary ?? ''
})
</script>

<template>
  <div class="fc" :data-state="state ?? 'ready'" :title="summary ? `${name}\n${summary}` : name">
    <component
      :is="clickable ? 'button' : 'div'"
      :type="clickable ? 'button' : undefined"
      class="fc__body"
      :aria-label="clickable ? `打开 ${name}` : undefined"
      @click="clickable && emit('open')"
    >
      <span class="fc__badge" :data-tone="tone" aria-hidden="true">{{ badge }}</span>
      <b class="fc__name">{{ name }}</b>
      <small class="fc__summary" :role="state === 'error' ? 'alert' : undefined">{{ label }}</small>
      <span
        v-if="state === 'uploading' && progress != null"
        class="fc__bar"
        :style="{ width: `${Math.max(4, Math.min(100, progress))}%` }"
        aria-hidden="true"
      ></span>
    </component>
    <button
      v-if="removable"
      type="button"
      class="fc__remove"
      :aria-label="`移除 ${name}`"
      @click="emit('remove')"
    >
      <X :size="11" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.fc {
  position: relative;
  flex: 0 0 auto;
  width: 188px;
  max-width: 100%;
}
.fc__body {
  position: relative;
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr);
  align-items: center;
  gap: 1px 9px;
  width: 100%;
  padding: 8px 10px;
  overflow: hidden;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: var(--color-page, #f6f8fc);
  color: inherit;
  font: inherit;
  text-align: left;
}
button.fc__body {
  cursor: pointer;
}
button.fc__body:hover {
  border-color: #c9d2fb;
}
button.fc__body:focus-visible,
.fc__remove:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 1px;
}
.fc[data-state='truncated'] .fc__body {
  border-color: #f1c78d;
  background: var(--color-warning-soft);
}
.fc[data-state='truncated'] .fc__summary {
  color: #8a5718;
}
.fc[data-state='error'] .fc__body {
  border-color: #f2b8c2;
  background: var(--color-danger-soft);
}
.fc[data-state='error'] .fc__summary {
  color: var(--color-danger);
}
.fc__badge {
  display: grid;
  grid-row: 1 / 3;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: #6b7790;
  color: white;
  font: 750 10.5px/1 var(--font-mono, ui-monospace, monospace);
  letter-spacing: -0.2px;
}
.fc__badge[data-tone='hdl'] {
  background: #5163e6;
}
.fc__badge[data-tone='constraint'] {
  background: #7a5af0;
}
.fc__badge[data-tone='log'] {
  background: #5d6a83;
}
.fc__badge[data-tone='code'] {
  background: #3f7fbf;
}
.fc__badge[data-tone='text'] {
  background: #7b869c;
}
.fc__badge[data-tone='pdf'] {
  background: #c2364b;
}
.fc__badge[data-tone='doc'] {
  background: #2b6cd4;
}
.fc__badge[data-tone='sheet'] {
  background: #1f8a63;
}
.fc__badge[data-tone='slide'] {
  background: #c8602a;
}
.fc__badge[data-tone='wave'] {
  background: #0f8b8d;
}
.fc__badge[data-tone='zip'] {
  background: #8a63c9;
}
.fc__badge[data-tone='image'] {
  background: #b0489a;
}
.fc__name {
  overflow: hidden;
  font-size: 12.5px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fc__summary {
  overflow: hidden;
  color: var(--color-subtle);
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fc__bar {
  position: absolute;
  bottom: 0;
  left: 0;
  height: 3px;
  background: var(--color-primary);
  transition: width 0.2s;
}
.fc__remove {
  position: absolute;
  top: -6px;
  right: -6px;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: 2px solid white;
  border-radius: 50%;
  background: #35415d;
  color: white;
  cursor: pointer;
}
@media (prefers-reduced-motion: reduce) {
  .fc__bar {
    transition: none;
  }
}
</style>
