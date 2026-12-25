<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { Ban, UploadCloud } from '@lucide/vue'

/**
 * 整页拖入框：把文件拖进浏览器窗口的任何位置都会弹出，松手就交给页面，不必对准某个小区域。
 * 只对“拖文件”有反应（拖文字、链接不弹出）；挂在哪个页面，就只在那个页面生效。
 * blocked 有内容时照常弹出但说明现在不能添加，松手不交出文件（同时避免浏览器直接打开这个文件）。
 */
const props = defineProps<{ title: string; hint?: string; blocked?: string }>()
const emit = defineEmits<{ files: [files: File[]] }>()

const visible = ref(false)
const layer = ref<HTMLElement>()
let depth = 0
let watchdog: ReturnType<typeof setTimeout> | undefined

const carriesFiles = (event: DragEvent) =>
  Array.from(event.dataTransfer?.types ?? []).includes('Files')

async function show() {
  // 拖动期间浏览器会持续发 dragover；一段时间没有再收到就认为拖动已经离开或取消。
  clearTimeout(watchdog)
  watchdog = setTimeout(hide, 1200)
  if (visible.value) return
  visible.value = true
  await nextTick()
  // 放进浏览器的顶层，这样即使页面上正开着对话框，拖入框也盖在最上面；旧浏览器退回普通的固定定位。
  try {
    layer.value?.showPopover?.()
  } catch {
    /* 已经显示或不支持时不影响拖入 */
  }
}
function hide() {
  clearTimeout(watchdog)
  depth = 0
  visible.value = false
}
function onEnter(event: DragEvent) {
  if (!carriesFiles(event)) return
  event.preventDefault()
  depth += 1
  void show()
}
function onOver(event: DragEvent) {
  if (!carriesFiles(event)) return
  // 必须取消默认行为，浏览器才允许在这里松手。
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
  void show()
}
function onLeave(event: DragEvent) {
  if (!carriesFiles(event)) return
  depth = Math.max(0, depth - 1)
  // relatedTarget 为空表示拖出了浏览器窗口。
  if (depth === 0 || event.relatedTarget === null) hide()
}
function onDrop(event: DragEvent) {
  if (!carriesFiles(event)) return
  event.preventDefault()
  const files = Array.from(event.dataTransfer?.files ?? [])
  hide()
  if (!props.blocked && files.length) emit('files', files)
}

onMounted(() => {
  window.addEventListener('dragenter', onEnter)
  window.addEventListener('dragover', onOver)
  window.addEventListener('dragleave', onLeave)
  window.addEventListener('drop', onDrop)
  window.addEventListener('dragend', hide)
  window.addEventListener('blur', hide)
})
onBeforeUnmount(() => {
  clearTimeout(watchdog)
  window.removeEventListener('dragenter', onEnter)
  window.removeEventListener('dragover', onOver)
  window.removeEventListener('dragleave', onLeave)
  window.removeEventListener('drop', onDrop)
  window.removeEventListener('dragend', hide)
  window.removeEventListener('blur', hide)
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="visible"
      ref="layer"
      class="file-drop"
      :class="{ 'file-drop--blocked': blocked }"
      popover="manual"
      aria-hidden="true"
    >
      <div class="file-drop__card">
        <span class="file-drop__icon">
          <Ban v-if="blocked" :size="30" :stroke-width="1.8" />
          <UploadCloud v-else :size="30" :stroke-width="1.8" />
        </span>
        <p class="file-drop__title">{{ blocked || title }}</p>
        <p v-if="!blocked && hint" class="file-drop__hint">{{ hint }}</p>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
/* 不拦截鼠标：拖动事件仍落在页面上，由窗口统一处理，拖入框只负责显示。 */
.file-drop {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: grid;
  place-items: center;
  width: 100vw;
  height: 100dvh;
  max-width: none;
  max-height: none;
  margin: 0;
  padding: 20px;
  border: 0;
  background: rgb(233 237 255 / 88%);
  color: var(--color-ink);
  pointer-events: none;
  animation: file-drop-in 0.14s ease-out;
}
.file-drop__card {
  display: grid;
  justify-items: center;
  gap: 8px;
  width: min(560px, 100%);
  padding: 44px 28px;
  border: 2px dashed var(--color-primary);
  border-radius: 26px;
  background: white;
  box-shadow: 0 40px 90px -40px rgb(65 84 210 / 55%);
  text-align: center;
}
.file-drop__icon {
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  margin-bottom: 6px;
  border-radius: 20px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
}
.file-drop__title {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.3px;
  overflow-wrap: anywhere;
}
.file-drop__hint {
  color: var(--color-muted);
  font-size: 13.5px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}
.file-drop--blocked .file-drop__card {
  border-color: #c9cfdd;
}
.file-drop--blocked .file-drop__icon {
  background: #f1f3f8;
  color: var(--color-muted);
}
@keyframes file-drop-in {
  from {
    opacity: 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .file-drop {
    animation: none;
  }
}
</style>
