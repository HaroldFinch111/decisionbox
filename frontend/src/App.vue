<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Layers3,
  LayoutDashboard,
  PanelsTopLeft,
  BookOpen,
  UserRound,
  Settings2,
  Plus,
  HardDrive,
  ArrowUpRight,
  Check,
  X,
  Menu,
  ShieldCheck,
} from 'lucide-vue-next'
import ConfirmDialog from './shared/ui/ConfirmDialog.vue'
import { request } from './shared/api/http'
import { changed, notify, report, ui } from './state'
import type { Task, Settings } from './types'
const route = useRoute(),
  router = useRouter()
const createOpen = ref(false),
  busy = ref(false),
  mobile = ref(false),
  mode = ref('local')
const form = ref({ title: '', question: '', context: '' })
const nav = [
  { path: '/', label: '工作台', icon: LayoutDashboard },
  { path: '/tasks', label: '审阅任务', icon: PanelsTopLeft },
  { path: '/experiences', label: '个人经验', icon: BookOpen },
  { path: '/profile', label: '我的画像', icon: UserRound },
]
const isActive = (path: string) => (path === '/' ? route.path === '/' : route.path.startsWith(path))
async function loadMode() {
  try {
    mode.value = (await request<Settings>('/settings')).mode
  } catch {}
}
onMounted(loadMode)
watch(() => ui.version, loadMode)
watch(
  () => route.fullPath,
  () => (mobile.value = false),
)
watch(
  () => route.query.new,
  (value) => {
    if (value) createOpen.value = true
  },
  { immediate: true },
)
function closeCreate() {
  createOpen.value = false
  if (route.query.new) router.replace({ path: route.path })
}
async function create() {
  if (!form.value.title.trim() || form.value.question.trim().length < 3) return
  busy.value = true
  try {
    const t = await request<Task>('/tasks', { body: form.value })
    closeCreate()
    form.value = { title: '', question: '', context: '' }
    changed()
    notify('任务已建立，接下来添加资料。')
    router.push('/tasks/' + t.id)
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
const valid = computed(() => !!form.value.title.trim() && form.value.question.trim().length >= 3)
</script>
<template>
  <a class="skip-link" href="#main">跳到主要内容</a>
  <aside class="sidebar" :class="{ 'is-open': mobile }">
    <RouterLink to="/" class="brand"
      ><span class="brand-symbol"><Layers3 :size="23" /></span
      ><span>决策箱<small>DECISION BOX</small></span></RouterLink
    >
    <button class="button primary new-task" @click="createOpen = true">
      <Plus :size="17" />新建审阅任务
    </button>
    <div class="nav-label">个人工作空间</div>
    <nav aria-label="主导航">
      <RouterLink v-for="n in nav" :key="n.path" :to="n.path" :class="{ active: isActive(n.path) }"
        ><component :is="n.icon" :size="19" /><span>{{ n.label }}</span
        ><span v-if="isActive(n.path)" class="nav-dot"
      /></RouterLink>
    </nav>
    <div class="sidebar-note">
      <span class="eyebrow">ONE THOUGHT AT A TIME</span>
      <p>认真对待每一条信息。<br />把判断留在自己手里。</p>
      <span class="tiny-line" />
    </div>
    <div class="sidebar-bottom">
      <div class="local-save">
        <HardDrive :size="17" />
        <div>
          数据保存在本机<small><i class="online-dot" />个人本地工作空间</small>
        </div>
      </div>
      <RouterLink
        to="/settings"
        class="settings-link"
        :class="{ active: route.path === '/settings' }"
        ><Settings2 :size="18" />设置与数据<ArrowUpRight :size="14"
      /></RouterLink>
    </div>
  </aside>
  <div class="app-shell">
    <header class="topbar">
      <div class="row">
        <button class="icon-button mobile-menu" aria-label="打开导航" @click="mobile = !mobile">
          <Menu :size="20" /></button
        ><span class="muted">个人工作空间</span><span class="crumb">/</span
        ><span>{{ route.meta.title }}</span>
      </div>
      <div class="row topbar-right">
        <span class="mode-pill"
          ><span class="online-dot" />{{
            mode === 'api' ? 'API 模式 · 逐次确认' : '本地规则模式'
          }}</span
        ><span class="avatar">我</span>
      </div>
    </header>
    <main id="main"><RouterView :key="route.path" @create="createOpen = true" /></main>
    <footer class="app-footer">
      <span>你的资料，你的判断。</span><span><ShieldCheck :size="13" /> 经验更新始终由你确认</span>
    </footer>
  </div>
  <Transition name="toast"
    ><div v-if="ui.toast" class="toast" :class="{ error: ui.error }" role="status">
      <component :is="ui.error ? X : Check" :size="18" /><span>{{ ui.toast }}</span
      ><button class="icon-button" aria-label="关闭提示" @click="ui.toast = ''">
        <X :size="15" />
      </button></div
  ></Transition>
  <ConfirmDialog
    :open="createOpen"
    title="从一个具体问题开始"
    confirm-text="建立任务"
    :busy="busy"
    :disabled="!valid"
    wide
    @cancel="closeCreate"
    @confirm="create"
  >
    <p class="dialog-intro">写下你想解决的疑问，再让资料围绕它展开。</p>
    <form @submit.prevent="create">
      <label
        >任务名称<input
          v-model="form.title"
          maxlength="120"
          placeholder="例如，改善我的晚间学习方式"
          required /></label
      ><label
        >当前问题<textarea
          v-model="form.question"
          rows="3"
          minlength="3"
          maxlength="2000"
          placeholder="你现在最想弄清楚什么？"
          required
        /></label
      ><label
        >补充情境 <span class="muted">可选</span
        ><textarea
          v-model="form.context"
          rows="2"
          maxlength="3000"
          placeholder="这次任务的限制、目标或特别关注点"
        /></label
      ><button class="sr-only" type="submit" :disabled="busy || !valid">建立任务</button>
    </form>
  </ConfirmDialog>
</template>
