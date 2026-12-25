<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, Download, ZoomIn, ZoomOut } from '@lucide/vue'
import {
  AnnotationMode,
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentLoadingTask,
  type PDFDocumentProxy,
  type RenderTask,
} from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

// 服务器曾把 .mjs 按 application/octet-stream 返回（2026-11-06 已在 nginx 修正），这个错误响应带着 30 天
// immutable 缓存留在了浏览器里。加版本参数换一个缓存键，让浏览器重新取回类型正确的 worker。
GlobalWorkerOptions.workerSrc = `${workerUrl}?v=mjs-type`

/**
 * 在页面内预览 PDF：文件先作为二进制取回，再逐页绘制到画布。
 * 只绘制当前页并限制画布像素；不渲染表单与批注，也不执行 PDF 中的脚本。
 */
const props = defineProps<{ load: () => Promise<Blob>; label: string; filename?: string }>()
const emit = defineEmits<{ download: [] }>()

const canvas = ref<HTMLCanvasElement>()
const box = ref<HTMLElement>()
const loading = ref(false)
const rendering = ref(false)
const error = ref('')
const pages = ref(0)
const page = ref(1)
const zoom = ref(100)
const ZOOMS = [50, 75, 100, 125, 150, 200]
let pdf: PDFDocumentProxy | null = null
let loader: PDFDocumentLoadingTask | null = null
let task: RenderTask | null = null
let version = 0
let renderVersion = 0
let alive = true
let queue: Promise<void> = Promise.resolve()

function render() {
  const own = ++renderVersion
  task?.cancel()
  queue = queue
    .catch(() => undefined)
    .then(async () => {
      if (!alive || own !== renderVersion || !pdf || !canvas.value) return
      rendering.value = true
      error.value = ''
      try {
        const current = await pdf.getPage(page.value)
        if (!alive || own !== renderVersion || !canvas.value) return
        const base = current.getViewport({ scale: 1 })
        const width = Math.max(240, (box.value?.clientWidth || 900) - 32)
        const scale = (Math.min(width / base.width, 1.6) * zoom.value) / 100
        const viewport = current.getViewport({ scale })
        // 高清屏最多两倍，单页画布不超过约 400 万像素，避免大图占满内存。
        const density = Math.min(
          window.devicePixelRatio || 1,
          2,
          Math.sqrt(4_000_000 / (viewport.width * viewport.height)),
        )
        const target = canvas.value
        target.width = Math.max(1, Math.floor(viewport.width * density))
        target.height = Math.max(1, Math.floor(viewport.height * density))
        target.style.width = `${Math.floor(viewport.width)}px`
        target.style.height = `${Math.floor(viewport.height)}px`
        task = current.render({
          canvas: target,
          viewport,
          transform: [density, 0, 0, density, 0, 0],
          annotationMode: AnnotationMode.DISABLE,
        })
        await task.promise
      } catch (reason) {
        if (
          alive &&
          own === renderVersion &&
          (reason as Error)?.name !== 'RenderingCancelledException'
        )
          error.value = '这一页暂时无法预览，可以重试或下载原文件查看。'
      } finally {
        if (own === renderVersion) rendering.value = false
      }
    })
  return queue
}

async function open() {
  const own = ++version
  ++renderVersion
  task?.cancel()
  const previous = loader
  loader = null
  pdf = null
  loading.value = true
  error.value = ''
  pages.value = 0
  page.value = 1
  zoom.value = 100
  if (box.value) box.value.scrollTop = 0
  try {
    await previous?.destroy()
    const bytes = new Uint8Array(await (await props.load()).arrayBuffer())
    if (!alive || own !== version) return
    const current = getDocument({
      data: bytes,
      enableXfa: false,
      cMapUrl: `${import.meta.env.BASE_URL}pdfjs/cmaps/`,
      cMapPacked: true,
      standardFontDataUrl: `${import.meta.env.BASE_URL}pdfjs/standard_fonts/`,
      wasmUrl: `${import.meta.env.BASE_URL}pdfjs/wasm/`,
      maxImageSize: 16_000_000,
      canvasMaxAreaInBytes: 16 * 1024 * 1024,
    })
    loader = current
    const opened = await current.promise
    if (!alive || own !== version) {
      await current.destroy()
      return
    }
    pdf = opened
    pages.value = opened.numPages
    await nextTick()
    await render()
  } catch (reason) {
    if (alive && own === version)
      error.value =
        (reason as Error)?.name === 'PasswordException'
          ? '这份 PDF 设置了密码，无法预览，请让学生上传未加密的版本。'
          : 'PDF 暂时无法预览，可以重试或下载原文件查看。'
  } finally {
    if (own === version) loading.value = false
  }
}

watch(() => props.load, open, { immediate: true })
watch([page, zoom], () => {
  if (pdf) void render()
})
watch(page, () => {
  if (box.value) box.value.scrollTop = 0
})

let observer: ResizeObserver | undefined
let lastWidth = 0
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !box.value) return
  observer = new ResizeObserver(() => {
    const width = box.value?.clientWidth || 0
    if (width === lastWidth) return
    lastWidth = width
    if (pdf && !loading.value) void render()
  })
  observer.observe(box.value)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  alive = false
  version += 1
  renderVersion += 1
  task?.cancel()
  void loader?.destroy().catch(() => undefined)
  if (canvas.value) canvas.value.width = canvas.value.height = 1
})

function stepZoom(direction: 1 | -1) {
  const index = ZOOMS.indexOf(zoom.value) + direction
  if (index >= 0 && index < ZOOMS.length) zoom.value = ZOOMS[index]!
}
</script>

<template>
  <section class="pdf" :aria-label="`${label} 预览`">
    <div class="pdf__bar">
      <div class="pdf__group">
        <button
          type="button"
          class="pdf__btn"
          aria-label="上一页"
          :disabled="loading || page <= 1"
          @click="page--"
        >
          <ChevronLeft :size="17" aria-hidden="true" />
        </button>
        <span class="pdf__page" aria-live="polite">{{ pages ? page : 0 }} / {{ pages }} 页</span>
        <button
          type="button"
          class="pdf__btn"
          aria-label="下一页"
          :disabled="loading || page >= pages"
          @click="page++"
        >
          <ChevronRight :size="17" aria-hidden="true" />
        </button>
      </div>
      <div class="pdf__group">
        <button
          type="button"
          class="pdf__btn"
          aria-label="缩小"
          :disabled="loading || !pages || zoom <= ZOOMS[0]!"
          @click="stepZoom(-1)"
        >
          <ZoomOut :size="16" aria-hidden="true" />
        </button>
        <span class="pdf__page">{{ zoom }}%</span>
        <button
          type="button"
          class="pdf__btn"
          aria-label="放大"
          :disabled="loading || !pages || zoom >= ZOOMS[ZOOMS.length - 1]!"
          @click="stepZoom(1)"
        >
          <ZoomIn :size="16" aria-hidden="true" />
        </button>
        <button type="button" class="pdf__download" @click="emit('download')">
          <Download :size="15" aria-hidden="true" />下载原文件
        </button>
      </div>
    </div>
    <div ref="box" class="pdf__pages" :aria-busy="loading || rendering">
      <p v-if="loading" class="pdf__note" role="status">正在载入 PDF…</p>
      <p v-else-if="error" class="pdf__note pdf__note--error" role="alert">
        {{ error }}<button type="button" class="pdf__retry" @click="open">重试</button>
      </p>
      <canvas
        v-show="pages > 0 && !error"
        ref="canvas"
        role="img"
        :aria-label="`${label}第 ${page} 页`"
      />
    </div>
  </section>
</template>

<style scoped>
.pdf {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}
.pdf__bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid rgb(32 42 67 / 7%);
}
.pdf__group {
  display: flex;
  align-items: center;
  gap: 4px;
}
.pdf__btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--color-muted);
}
.pdf__btn:hover:not(:disabled) {
  background: var(--color-hover);
  color: var(--color-primary-hover);
}
.pdf__btn:disabled {
  opacity: 0.4;
}
.pdf__page {
  min-width: 64px;
  color: var(--color-ink-soft);
  font-size: 12.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  text-align: center;
}
.pdf__download {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  margin-left: 6px;
  padding: 0 10px;
  border: 1px solid #e1e6f3;
  border-radius: 9px;
  background: white;
  color: var(--color-ink-soft);
  font-size: 12.5px;
  font-weight: 750;
}
.pdf__pages {
  flex: 1;
  min-height: 0;
  padding: 16px;
  overflow: auto;
  background: #e8ebf2;
}
canvas {
  display: block;
  margin: 0 auto;
  background: white;
  box-shadow: 0 2px 10px rgb(28 39 92 / 18%);
}
.pdf__note {
  margin: 40px auto;
  max-width: 360px;
  color: var(--color-muted);
  font-size: 13px;
  text-align: center;
}
.pdf__note--error {
  color: var(--color-danger);
}
.pdf__retry {
  margin-left: 8px;
  border: 0;
  background: none;
  color: var(--color-primary-hover);
  font-weight: 800;
  text-decoration: underline;
}
</style>
