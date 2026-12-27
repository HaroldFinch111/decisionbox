<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import {
  PanelLeft,
  SquarePen,
  GraduationCap,
  Globe2,
  Cpu,
  ArrowUp,
  Paperclip,
  X,
  BookOpen,
  SlidersHorizontal,
  Settings2,
  FileText,
  Check,
  CheckCheck,
  ChevronRight,
  MessageSquare,
  Quote,
  ThumbsUp,
  Flag,
  Square,
  ArrowRight,
  RotateCcw,
  Pencil,
  Trash2,
  ShieldCheck,
  Layers,
  Pause,
  Play,
  Plus,
  Download,
} from 'lucide-vue-next'
import { request, requestBlob, apiMessage } from '../shared/api/http'
import ModalFrame from '../components/ModalFrame.vue'
import ModelSettings from '../components/ModelSettings.vue'
import RichText from '../components/RichText.vue'
import type {
  Domain,
  DomainDetail,
  Conversation,
  ConversationDetail,
  Candidate,
  Message,
  Material,
  Job,
  Draft,
  Knowledge,
  Settings,
  Evidence,
} from '../agent-types'
const domains = ref<Domain[]>([])
const domainId = ref('postgrad')
const currentDomain = computed(() => domains.value.find((d) => d.id === domainId.value))
const history = ref<Conversation[]>([])
const detail = ref<ConversationDetail>()
const domainDetail = ref<DomainDetail>()
const settings = ref<Settings>()
const loading = ref(true),
  busy = ref(false),
  error = ref(''),
  notice = ref('')
const text = ref(''),
  focus = ref(''),
  intent = ref<'extract' | 'chat'>('extract')
const attachmentIds = ref<string[]>([]),
  selected = ref<string[]>([])
const sidebarOpen = ref(false),
  sidebarHidden = ref(false)
const narrowViewport = ref(false)
const drawerOpen = computed(() => narrowViewport.value && sidebarOpen.value)
const sidebar = ref<HTMLElement>(),
  navToggle = ref<HTMLButtonElement>()
let viewportQuery: MediaQueryList | undefined
const fileInput = ref<HTMLInputElement>(),
  composer = ref<HTMLTextAreaElement>(),
  scroller = ref<HTMLElement>()
const panel = ref<
  '' | 'knowledge' | 'rules' | 'source' | 'draft' | 'feedback' | 'rename' | 'settings' | 'materials'
>('')
const sourceBack = ref<typeof panel.value>('')
const source = ref<Material>(),
  sourceEvidence = ref<Evidence>(),
  draft = ref<Draft>(),
  editing = ref<Knowledge>()
const editValue = ref({ title: '', content: '', conditions: '', uncertainty: '' })
const confirmDelete = ref(''),
  ruleRequest = ref(''),
  feedbackKind = ref('omitted'),
  feedbackReason = ref(''),
  rename = ref('')
const feedbackTarget = ref<{ message: Message; candidate?: Candidate }>()
let epoch = 0,
  polling = false,
  alive = true
let timer: ReturnType<typeof setTimeout> | undefined
const seenDraftJobs = new Set<string>()
const inputDrafts = new Map<string, { text: string; focus: string; intent: 'extract' | 'chat' }>()
const activeJob = computed(() =>
  detail.value?.jobs.find((j) => ['queued', 'running'].includes(j.state)),
)
const attachments = computed(
  () => detail.value?.materials.filter((m) => attachmentIds.value.includes(m.id)) || [],
)
const pendingDrafts = computed(
  () => domainDetail.value?.drafts.filter((d) => d.state === 'pending') || [],
)
const modelReady = computed(
  () => settings.value?.mode === 'api' && settings.value.has_key && settings.value.model,
)
const icons = { postgrad: GraduationCap, abroad: Globe2, eda: Cpu }
const relationLabels: Record<string, string> = {
  supplement: '补充',
  duplicate: '已有认知',
  conflict: '存在冲突',
  outside: '新的线索',
  conditional: '条件性有用',
}
const jobLabel = computed(() =>
  activeJob.value?.kind === 'fusion'
    ? '正在对照当前领域知识生成融合草案'
    : activeJob.value?.kind === 'improve'
      ? '正在整理提取规则草案'
      : activeJob.value?.coverage.total
        ? '正在逐批阅读资料'
        : '正在组织回答',
)
const canSend = computed(
  () =>
    !busy.value &&
    !activeJob.value &&
    (intent.value === 'extract'
      ? !!text.value.trim() || !!attachmentIds.value.length
      : !!text.value.trim()),
)
const root = (d = domainId.value) => `/v3/domains/${d}`
const conversationPath = () => `${root()}/conversations/${detail.value!.id}`
const requestId = () => crypto.randomUUID()
const pendingSubmissions = new Map<string, string>()
async function enqueue(endpoint: string, body: Record<string, unknown>) {
  const signature = endpoint + JSON.stringify(body)
  const id = pendingSubmissions.get(signature) || requestId()
  pendingSubmissions.set(signature, id)
  const job = await request<Job>(endpoint, { body: { ...body, request_id: id } })
  pendingSubmissions.delete(signature)
  return job
}
function messageError(e: unknown, fallback = '操作未能完成。') {
  error.value = apiMessage(e, fallback)
}
function date(value: string) {
  return new Date(value).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
}
function resizeInput() {
  const el = composer.value
  if (el) {
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 220)}px`
  }
}
async function scrollBottom() {
  await nextTick()
  if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
}
function collapseSidebar() {
  sidebarOpen.value = false
  sidebarHidden.value = true
  nextTick(() => navToggle.value?.focus())
}
function expandSidebar() {
  sidebarHidden.value = false
  sidebarOpen.value = narrowViewport.value
  nextTick(() => sidebar.value?.querySelector('button')?.focus())
}
function updateViewport(event: MediaQueryList | MediaQueryListEvent) {
  narrowViewport.value = event.matches
  if (!event.matches) sidebarOpen.value = false
}
function sidebarKeyboard(event: KeyboardEvent) {
  if (!drawerOpen.value) return
  if (event.key === 'Escape') {
    event.preventDefault()
    sidebarOpen.value = false
  } else if (event.key === 'Tab') {
    const controls = sidebar.value?.querySelectorAll<HTMLElement>(
      'button:not(:disabled), a[href], [tabindex="0"]',
    )
    const first = controls?.[0],
      last = controls?.[controls.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last?.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first?.focus()
    }
  }
}
watch(drawerOpen, (open, wasOpen) => {
  if (!open && wasOpen && sidebar.value?.contains(document.activeElement)) {
    nextTick(() => navToggle.value?.focus())
  }
})
async function openSettings() {
  sidebarOpen.value = false
  await nextTick()
  panel.value = 'settings'
}
function focusExtraction() {
  intent.value = 'extract'
  composer.value?.focus()
}
function openRename() {
  if (detail.value) {
    rename.value = detail.value.title
    panel.value = 'rename'
  }
}
function resetPanels() {
  panel.value = ''
  source.value = undefined
  sourceBack.value = ''
  sourceEvidence.value = undefined
  draft.value = undefined
  editing.value = undefined
  confirmDelete.value = ''
  ruleRequest.value = ''
  feedbackTarget.value = undefined
  feedbackReason.value = ''
}
async function loadSettings() {
  settings.value = await request<Settings>('/settings')
}
async function loadDomain(captured = epoch) {
  const d = domainId.value
  const [list, state] = await Promise.all([
    request<Conversation[]>(`${root(d)}/conversations`),
    request<DomainDetail>(root(d)),
  ])
  if (captured !== epoch) return
  history.value = list
  domainDetail.value = state
}
async function loadConversation(id: string, captured = epoch, quiet = false) {
  const d = domainId.value,
    value = await request<ConversationDetail>(`${root(d)}/conversations/${id}`)
  if (captured !== epoch || d !== domainId.value) return
  const oldCount = detail.value?.messages.length || 0
  detail.value = value
  if (!quiet || value.messages.length !== oldCount) await scrollBottom()
}
async function switchDomain(id: string) {
  if (id === domainId.value && !loading.value) {
    sidebarOpen.value = false
    return
  }
  inputDrafts.set(domainId.value, { text: text.value, focus: focus.value, intent: intent.value })
  ++epoch
  domainId.value = id
  detail.value = undefined
  domainDetail.value = undefined
  history.value = []
  selected.value = []
  attachmentIds.value = []
  error.value = ''
  notice.value = ''
  loading.value = true
  resetPanels()
  sidebarOpen.value = false
  const saved = inputDrafts.get(id)
  text.value = saved?.text || ''
  focus.value = saved?.focus || ''
  intent.value = saved?.intent || 'extract'
  const captured = epoch
  try {
    await loadDomain(captured)
  } catch (e) {
    if (captured === epoch) messageError(e)
  } finally {
    if (captured === epoch) loading.value = false
    await nextTick()
    resizeInput()
  }
}
async function openConversation(c: Conversation) {
  if (text.value.trim() && !window.confirm('当前输入尚未发送。确定离开并清空这段输入吗？'))
    return false
  ++epoch
  detail.value = undefined
  selected.value = []
  attachmentIds.value = []
  text.value = ''
  focus.value = ''
  error.value = ''
  notice.value = ''
  resetPanels()
  sidebarOpen.value = false
  loading.value = true
  const captured = epoch
  try {
    await loadConversation(c.id, captured)
    await loadDomain(captured)
    return captured === epoch
  } catch (e) {
    if (captured === epoch) messageError(e)
  } finally {
    if (captured === epoch) loading.value = false
  }
}
function newConversation() {
  if (text.value.trim() && !window.confirm('当前输入尚未发送。确定离开并清空这段输入吗？')) return
  ++epoch
  detail.value = undefined
  selected.value = []
  attachmentIds.value = []
  text.value = ''
  focus.value = ''
  error.value = ''
  notice.value = ''
  resetPanels()
  sidebarOpen.value = false
  loading.value = false
  nextTick(() => composer.value?.focus())
}
async function ensureConversation() {
  if (detail.value) return detail.value.id
  const captured = epoch,
    c = await request<Conversation>(`${root()}/conversations`, { body: { title: '新对话' } })
  if (captured !== epoch) throw new Error('navigation changed')
  detail.value = { ...c, messages: [], materials: [], jobs: [], drafts: [], feedback: [] }
  history.value.unshift(c)
  return c.id
}
async function savePasted() {
  const content = text.value.trim()
  if (!content) return
  await ensureConversation()
  const material = await request<Material>(`${conversationPath()}/texts`, {
    body: { title: content.split('\n')[0].slice(0, 48) || '粘贴的资料', text: content },
  })
  detail.value!.materials.push(material)
  attachmentIds.value.push(material.id)
  text.value = ''
  resizeInput()
  notice.value = '资料已保存在本机，尚未调用模型。'
}
async function saveOnly() {
  busy.value = true
  error.value = ''
  try {
    await savePasted()
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
async function send() {
  if (!canSend.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  const captured = epoch
  try {
    await ensureConversation()
    if (intent.value === 'extract' && text.value.trim()) await savePasted()
    const content = intent.value === 'extract' ? focus.value.trim() : text.value.trim()
    const job = await enqueue(`${conversationPath()}/turns`, {
      content,
      document_ids: intent.value === 'extract' ? attachmentIds.value : [],
      intent: intent.value,
    })
    if (captured !== epoch) return
    detail.value!.jobs.push(job)
    text.value = ''
    focus.value = ''
    attachmentIds.value = []
    selected.value = []
    notice.value = ''
    await loadConversation(detail.value!.id, captured)
    await loadDomain(captured)
    resizeInput()
  } catch (e) {
    if (captured === epoch) messageError(e)
  } finally {
    busy.value = false
  }
}
async function upload(event: Event) {
  const files = Array.from((event.target as HTMLInputElement).files || [])
  if (!files.length) return
  busy.value = true
  error.value = ''
  try {
    await ensureConversation()
    for (const file of files) {
      const body = new FormData()
      body.append('file', file)
      const material = await request<Material>(`${conversationPath()}/files`, {
        body,
        timeoutMs: 35000,
      })
      detail.value!.materials.push(material)
      attachmentIds.value.push(material.id)
    }
    intent.value = 'extract'
    notice.value = '资料已保存在本机，发送后开始提取。'
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
async function poll() {
  if (!alive) return
  if (!polling && activeJob.value && detail.value) {
    polling = true
    const captured = epoch,
      id = detail.value.id,
      before = activeJob.value.id
    try {
      await loadConversation(id, captured, true)
      if (captured === epoch) {
        const job = detail.value?.jobs.find((j) => j.id === before)
        if (job && !['queued', 'running'].includes(job.state)) {
          await loadDomain(captured)
          if (captured === epoch && job.draft_id && !seenDraftJobs.has(job.id)) {
            seenDraftJobs.add(job.id)
            await showDraft(job.draft_id)
          }
          if (captured === epoch && job.error && job.kind !== 'turn') error.value = job.error
        }
      }
    } catch (e) {
      if (captured === epoch) messageError(e)
    } finally {
      polling = false
    }
  }
  if (alive) timer = setTimeout(poll, 1500)
}
async function stopJob() {
  if (!activeJob.value || !detail.value) return
  const captured = epoch,
    id = detail.value.id,
    endpoint = `${root()}/jobs/${activeJob.value.id}/cancel`
  try {
    await request(endpoint, { body: {} })
    if (captured !== epoch) return
    await loadConversation(id, captured)
    await loadDomain(captured)
  } catch (e) {
    if (captured === epoch) messageError(e)
  }
}
async function fuse() {
  if (!selected.value.length || !detail.value) return
  busy.value = true
  error.value = ''
  try {
    const job = await enqueue(`${conversationPath()}/fusion`, { candidate_ids: selected.value })
    detail.value.jobs.push(job)
    await scrollBottom()
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
async function showDraft(id: string) {
  const captured = epoch
  try {
    const value = await request<Draft>(`${root()}/drafts/${id}`)
    if (captured === epoch) {
      draft.value = value
      panel.value = 'draft'
    }
  } catch (e) {
    if (captured === epoch) messageError(e)
  }
}
async function confirmDraft() {
  if (!draft.value) return
  busy.value = true
  error.value = ''
  try {
    draft.value = await request<Draft>(`${root()}/drafts/${draft.value.id}/confirm`, {
      body: {
        expected_revision:
          draft.value.kind === 'fusion'
            ? draft.value.knowledge_revision
            : draft.value.rule_revision,
      },
    })
    await loadDomain()
    if (detail.value) await loadConversation(detail.value.id, epoch, true)
    notice.value =
      draft.value.kind === 'fusion'
        ? '已将确认的理解保存到当前领域画像。'
        : '提取规则已确认，将用于当前领域的后续请求。'
    selected.value = []
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
async function dismissDraft() {
  if (!draft.value) return
  try {
    await request(`${root()}/drafts/${draft.value.id}/dismiss`, { body: {} })
    panel.value = ''
    await loadDomain()
  } catch (e) {
    messageError(e)
  }
}
async function showSource(materialId: string, evidence?: Evidence) {
  error.value = ''
  const captured = epoch,
    back = panel.value
  try {
    const value = await request<Material>(`${root()}/materials/${materialId}`)
    if (captured !== epoch) return
    source.value = value
    sourceEvidence.value = evidence
    sourceBack.value = back === 'source' ? sourceBack.value : back
    panel.value = 'source'
    await nextTick()
    document.getElementById(`segment-${evidence?.ordinal}`)?.scrollIntoView({ block: 'center' })
  } catch (e) {
    if (captured === epoch) messageError(e)
  }
}
function closeSource() {
  panel.value = sourceBack.value
  sourceBack.value = ''
  source.value = undefined
  sourceEvidence.value = undefined
}
function sourceParts(segment: { text: string; id: string }) {
  const ev = sourceEvidence.value
  if (!ev || ev.segment_id !== segment.id) return [segment.text, '', '']
  const i = segment.text.indexOf(ev.quote)
  return i < 0
    ? [segment.text, '', '']
    : [segment.text.slice(0, i), ev.quote, segment.text.slice(i + ev.quote.length)]
}
async function downloadSource() {
  if (!source.value) return
  const material = source.value
  try {
    const blob = await requestBlob(`${root()}/materials/${material.id}/download`)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = material.filename
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e) {
    messageError(e)
  }
}
function toggleCandidate(id: string) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((i) => i !== id)
    : [...selected.value, id]
}
function openFeedback(message: Message, candidate?: Candidate) {
  feedbackTarget.value = { message, candidate }
  feedbackKind.value = 'omitted'
  feedbackReason.value = ''
  panel.value = 'feedback'
}
async function submitFeedback(kind = feedbackKind.value, quickMessage?: Message) {
  const target = quickMessage
    ? { message: quickMessage, candidate: undefined }
    : feedbackTarget.value
  if (!target || !detail.value) return
  busy.value = true
  try {
    const result = await request<{ draft: Draft | null }>(`${conversationPath()}/feedback`, {
      body: {
        message_id: target.message.id,
        candidate_id: target.candidate?.id || null,
        kind,
        reason: quickMessage ? '' : feedbackReason.value,
      },
    })
    panel.value = ''
    notice.value = '反馈已记录。长期提取规则需要另行确认后生效。'
    await loadDomain()
    await loadConversation(detail.value.id, epoch, true)
    if (result.draft) {
      draft.value = result.draft
      panel.value = 'draft'
    }
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
async function pauseImprovement() {
  try {
    await request(`${root()}/improvement`, {
      method: 'PUT',
      body: { paused: !domainDetail.value!.improvement_paused },
    })
    await loadDomain()
  } catch (e) {
    messageError(e)
  }
}
async function generateRule() {
  if (!ruleRequest.value.trim()) return
  busy.value = true
  try {
    await ensureConversation()
    const job = await enqueue(`${conversationPath()}/improve`, { content: ruleRequest.value })
    detail.value!.jobs.push(job)
    ruleRequest.value = ''
    panel.value = ''
    await scrollBottom()
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
function startEdit(k: Knowledge) {
  editing.value = k
  editValue.value = {
    title: k.title,
    content: k.content,
    conditions: k.conditions,
    uncertainty: k.uncertainty,
  }
}
async function saveEdit() {
  if (!editing.value || !domainDetail.value) return
  busy.value = true
  try {
    await request(`${root()}/knowledge/${editing.value.id}`, {
      method: 'PUT',
      body: { ...editValue.value, expected_revision: domainDetail.value.knowledge_revision },
    })
    editing.value = undefined
    await loadDomain()
    notice.value = '知识修改已保存。'
  } catch (e) {
    messageError(e)
  } finally {
    busy.value = false
  }
}
async function removeEntry(id: string, kind: 'knowledge' | 'rules') {
  if (!domainDetail.value) return
  try {
    await request(
      `${root()}/${kind}/${id}?expected_revision=${kind === 'knowledge' ? domainDetail.value.knowledge_revision : domainDetail.value.rule_revision}`,
      { method: 'DELETE' },
    )
    confirmDelete.value = ''
    await loadDomain()
  } catch (e) {
    messageError(e)
  }
}
async function saveRename() {
  if (!detail.value) return
  try {
    await request(conversationPath(), { method: 'PATCH', body: { title: rename.value } })
    await loadConversation(detail.value.id, epoch, true)
    await loadDomain()
    panel.value = ''
  } catch (e) {
    messageError(e)
  }
}
async function reuseMaterial(id: string) {
  if (!detail.value?.materials.some((m) => m.id === id)) {
    const cid = source.value?.conversation_id
    const c = history.value.find((c) => c.id === cid)
    if (!c) {
      error.value = '来源对话暂不可用，请从当前领域的历史记录打开。'
      return
    }
    if (!(await openConversation(c))) return
  }
  if (!detail.value?.materials.some((m) => m.id === id)) return
  if (!attachmentIds.value.includes(id)) attachmentIds.value.push(id)
  intent.value = 'extract'
  panel.value = ''
  nextTick(() => composer.value?.focus())
}
function chatSuggestion() {
  intent.value = 'chat'
  text.value = `我想梳理${currentDomain.value?.name}方向，请先帮我明确需要补充哪些个人信息。`
  nextTick(() => {
    resizeInput()
    composer.value?.focus()
  })
}
function keyboard(event: KeyboardEvent) {
  if (
    event.key === 'Enter' &&
    !event.shiftKey &&
    !event.isComposing &&
    (event.ctrlKey || event.metaKey)
  ) {
    event.preventDefault()
    send()
  }
}
onMounted(async () => {
  viewportQuery = window.matchMedia?.('(max-width: 800px)')
  if (viewportQuery) {
    updateViewport(viewportQuery)
    viewportQuery.addEventListener('change', updateViewport)
  }
  try {
    domains.value = await request<Domain[]>('/v3/domains')
    await Promise.all([loadDomain(), loadSettings()])
  } catch (e) {
    messageError(e)
  } finally {
    loading.value = false
    poll()
  }
})
onBeforeUnmount(() => {
  alive = false
  ++epoch
  if (timer) clearTimeout(timer)
  viewportQuery?.removeEventListener('change', updateViewport)
})
</script>
<template>
  <div :class="['app-shell', { 'sidebar-hidden': sidebarHidden }]">
    <a class="skip-link" href="#composer" :inert="drawerOpen || undefined">跳到消息输入框</a>
    <button
      v-if="drawerOpen"
      class="nav-scrim"
      aria-label="关闭导航"
      tabindex="-1"
      @click="sidebarOpen = false"
    />
    <aside
      id="domain-navigation"
      ref="sidebar"
      :class="['sidebar', { 'mobile-open': drawerOpen }]"
      aria-label="领域与对话导航"
      :role="drawerOpen ? 'dialog' : undefined"
      :aria-modal="drawerOpen || undefined"
      @keydown="sidebarKeyboard"
    >
      <div class="sidebar-brand">
        <span class="brand-mark"><Layers :size="20" /></span><span>决策箱</span
        ><button
          class="icon-button sidebar-collapse"
          aria-label="收起侧边栏"
          @click="collapseSidebar"
        >
          <PanelLeft :size="19" />
        </button>
      </div>
      <button class="new-chat" :disabled="busy" @click="newConversation">
        <SquarePen :size="18" /><span>新建对话</span><span class="shortcut">＋</span>
      </button>
      <div class="nav-section-label">领域 Agent</div>
      <nav class="domain-nav" aria-label="选择领域">
        <button
          v-for="d in domains"
          :key="d.id"
          :class="['nav-row', { active: d.id === domainId }]"
          :aria-current="d.id === domainId ? 'page' : undefined"
          :disabled="busy"
          @click="switchDomain(d.id)"
        >
          <component :is="icons[d.id as keyof typeof icons]" :size="18" /><span>{{ d.name }}</span
          ><span v-if="d.id === domainId" class="domain-active-mark" aria-hidden="true" />
        </button>
      </nav>
      <div class="history-heading">
        <span class="nav-section-label">{{ currentDomain?.name }}对话</span
        ><span class="muted small">{{ history.length || '' }}</span>
      </div>
      <div class="history-list">
        <p v-if="!history.length" class="history-empty">新的思考，从这里开始。</p>
        <button
          v-for="c in history"
          :key="c.id"
          :class="['history-row', { active: detail?.id === c.id }]"
          :title="c.title"
          :aria-current="detail?.id === c.id ? 'true' : undefined"
          :disabled="busy"
          @click="openConversation(c)"
        >
          <MessageSquare :size="15" /><span>{{ c.title }}</span>
        </button>
      </div>
      <div class="sidebar-footer">
        <button class="nav-row" @click="openSettings">
          <Settings2 :size="18" /><span>设置与隐私</span>
        </button>
        <div class="local-status">
          <span class="status-dot" /><span>{{ modelReady ? settings?.model : '模型尚未启用' }}</span
          ><span class="local-tag">本机</span>
        </div>
      </div>
    </aside>
    <main class="main-pane" :inert="drawerOpen || undefined">
      <header class="topbar">
        <div class="topbar-leading">
          <button
            class="icon-button nav-toggle"
            ref="navToggle"
            aria-label="展开领域与对话导航"
            aria-controls="domain-navigation"
            :aria-expanded="narrowViewport ? sidebarOpen : !sidebarHidden"
            @click="expandSidebar"
          >
            <PanelLeft :size="20" /></button
          ><span class="domain-title"
            >{{ currentDomain?.name || '决策箱' }}<span class="muted agent-word">Agent</span></span
          ><span class="domain-separation">独立领域</span>
        </div>
        <div class="toolbar-actions">
          <button
            v-if="detail?.materials.length"
            class="toolbar-button"
            aria-label="查看当前对话资料"
            title="对话资料"
            @click="panel = 'materials'"
          >
            <FileText :size="17" /><span>资料 {{ detail.materials.length }}</span></button
          ><button
            class="toolbar-button"
            aria-label="查看当前领域画像"
            title="我的画像"
            @click="panel = 'knowledge'"
          >
            <BookOpen :size="17" /><span>我的画像</span
            ><span v-if="domainDetail?.knowledge.length" class="count">{{
              domainDetail.knowledge.length
            }}</span></button
          ><button
            class="toolbar-button"
            aria-label="查看当前领域提取规则"
            title="提取规则"
            @click="panel = 'rules'"
          >
            <SlidersHorizontal :size="17" /><span>提取规则</span
            ><span
              v-if="pendingDrafts.some((d) => d.kind === 'rule')"
              class="pending-dot"
              aria-label="有待确认草案"
            />
          </button>
        </div>
      </header>
      <div v-if="error && !panel" class="page-message notice" role="alert">
        <span>{{ error }}</span><button
          class="icon-button"
          aria-label="关闭错误提示"
          @click="error = ''"
        >
          <X :size="17" />
        </button>
      </div>
      <div v-if="notice && !panel" class="page-message toast" role="status">
        <Check :size="16" /><span>{{ notice }}</span
        ><button class="icon-button" aria-label="关闭通知" @click="notice = ''">
          <X :size="16" />
        </button>
      </div>
      <div ref="scroller" class="conversation-scroll">
        <div v-if="loading" class="loading-state" role="status">正在读取本机记录…</div>
        <div v-else-if="!detail?.messages.length && !detail?.jobs.length" class="welcome">
          <div class="welcome-icon">
            <component :is="icons[domainId as keyof typeof icons]" :size="28" :stroke-width="1.4" />
          </div>
          <p class="eyebrow">{{ currentDomain?.name }} · 你的领域 Agent</p>
          <h1>让资料，成为自己的收获。</h1>
          <p class="welcome-description">
            {{ currentDomain?.subtitle }}<br />提供一份资料，一起发现值得留下的内容。
          </p>
          <div class="welcome-actions">
            <button class="suggestion" @click="focusExtraction">
              <FileText :size="20" /><span
                ><strong>提取一份资料</strong><small>粘贴文本，或上传文档</small></span
              ><ArrowRight :size="17" /></button
            ><button class="suggestion" @click="chatSuggestion">
              <MessageSquare :size="20" /><span
                ><strong>先聊聊我的方向</strong><small>从问题和关注点开始</small></span
              ><ArrowRight :size="17" />
            </button>
          </div>
          <p class="welcome-note"><ShieldCheck :size="15" />个人知识从空白开始，由你确认后积累。</p>
        </div>
        <div v-else class="thread">
          <div class="thread-heading">
            <span>{{ detail.title }}</span><button
              class="icon-button"
              title="重命名对话"
              aria-label="重命名对话"
              @click="openRename"
            >
              <Pencil :size="15" />
            </button>
          </div>
          <article
            v-for="message in detail.messages"
            :key="message.id"
            :class="['message', message.role]"
            :aria-label="message.role === 'user' ? '你的消息' : 'Agent 回复'"
          >
            <template v-if="message.role === 'user'"
              ><div class="user-bubble">
                <p v-if="message.content" class="preserve-text">{{ message.content }}</p>
                <div v-for="docId in message.document_ids" :key="docId" class="message-material">
                  <button @click="showSource(docId)">
                    <FileText :size="18" /><span>{{
                      detail.materials.find((m) => m.id === docId)?.title || '资料'
                    }}</span
                    ><ChevronRight :size="16" />
                  </button>
                </div></div
            ></template>
            <template v-else
              ><div class="assistant-heading">
                <span class="assistant-symbol"
                  ><component :is="icons[domainId as keyof typeof icons]" :size="17" /></span
                ><strong>{{ currentDomain?.name }} Agent</strong
                ><span class="muted small">AI 生成</span>
              </div>
              <RichText :text="message.content" />
              <div v-if="message.coverage" class="coverage">
                <CheckCheck v-if="message.coverage.complete" :size="15" /><Flag
                  v-else
                  :size="15"
                /><span
                  >{{ message.coverage.complete ? '已处理全部可解析片段' : '处理未完成' }} ·
                  {{ message.coverage.processed }} / {{ message.coverage.total }} 段</span
                >
              </div>
              <p v-for="warning in message.coverage?.warnings" :key="warning" class="notice small">
                {{ warning }}
              </p>
              <p v-if="message.error" class="notice" role="alert">{{ message.error }}</p>
              <div v-if="message.candidates?.length" class="candidate-list">
                <section
                  v-for="(candidate, index) in message.candidates"
                  :key="candidate.id"
                  :class="['extraction-candidate', { selected: selected.includes(candidate.id) }]"
                >
                  <div class="candidate-top">
                    <label class="candidate-selection"
                      ><input
                        type="checkbox"
                        :checked="selected.includes(candidate.id)"
                        :aria-label="`选择候选 ${index + 1} ${candidate.claim}`"
                        @change="toggleCandidate(candidate.id)"
                      /><span class="candidate-index">{{
                        String(index + 1).padStart(2, '0')
                      }}</span></label
                    ><span class="relation-label">{{
                      relationLabels[candidate.relation] || candidate.relation
                    }}</span>
                  </div>
                  <h3>{{ candidate.claim }}</h3>
                  <p class="candidate-paraphrase">
                    <span class="inline-label">Agent 转述</span>{{ candidate.paraphrase }}
                  </p>
                  <blockquote>
                    <Quote :size="15" />
                    <p>{{ candidate.evidence.quote }}</p>
                    <button
                      class="source-link"
                      @click="showSource(candidate.evidence.document_id, candidate.evidence)"
                    >
                      {{ candidate.evidence.document_title }} ·
                      {{ candidate.evidence.page ? `第 ${candidate.evidence.page} 页 · ` : '' }}第
                      {{ candidate.evidence.ordinal }} 段<ChevronRight :size="14" />
                    </button>
                  </blockquote>
                  <dl class="candidate-analysis">
                    <div>
                      <dt>与你的关联</dt>
                      <dd>{{ candidate.relevance }}</dd>
                    </div>
                    <div v-if="candidate.conditions">
                      <dt>适用条件</dt>
                      <dd>{{ candidate.conditions }}</dd>
                    </div>
                    <div v-if="candidate.limitations">
                      <dt>局限与证据</dt>
                      <dd>{{ candidate.limitations }}</dd>
                    </div>
                    <div v-if="candidate.inference">
                      <dt>Agent 推断</dt>
                      <dd>{{ candidate.inference }}</dd>
                    </div>
                    <div v-if="candidate.uncertainty">
                      <dt>尚待确认</dt>
                      <dd>{{ candidate.uncertainty }}</dd>
                    </div>
                  </dl>
                  <div class="candidate-footer">
                    <button
                      class="text-button"
                      :aria-pressed="selected.includes(candidate.id)"
                      @click="toggleCandidate(candidate.id)"
                    >
                      <Check v-if="selected.includes(candidate.id)" :size="15" /><Plus
                        v-else
                        :size="15"
                      />{{ selected.includes(candidate.id) ? '已选择' : '选择此条' }}</button
                    ><button class="text-button" @click="openFeedback(message, candidate)">
                      <Flag :size="14" />反馈
                    </button>
                  </div>
                </section>
              </div>
              <div v-if="message.coverage" class="message-actions">
                <button class="text-button" @click="submitFeedback('useful', message)">
                  <ThumbsUp :size="15" />{{
                    detail.feedback.some(
                      (f) => f.message_id === message.id && !f.candidate_id && f.kind === 'useful',
                    )
                      ? '已标记有用'
                      : '这次提取有用'
                  }}</button
                ><button class="text-button" @click="openFeedback(message)">
                  <Flag :size="15" />指出遗漏或误解</button
                ><span class="muted small">反馈可选</span>
              </div>
              <p v-if="message.coverage?.complete" class="small muted">
                处理覆盖率代表原文片段已交给模型阅读，仍可能存在遗漏或误解。
              </p>
            </template>
          </article>
          <div v-if="activeJob" class="job-progress" role="status" aria-live="polite">
            <span class="working-indicator" />
            <div>
              <p>{{ jobLabel }}…</p>
              <p v-if="activeJob.coverage.total" class="small muted">
                已处理 {{ activeJob.coverage.processed }} / {{ activeJob.coverage.total }} 段 ·
                {{ activeJob.coverage.completed_batches }} /
                {{ activeJob.coverage.total_batches }} 批
              </p>
              <p v-else class="small muted">可以停止，系统不会自动重试模型请求。</p>
            </div>
          </div>
          <div
            v-for="j in detail.jobs.filter(
              (j) => j.kind !== 'turn' && !['queued', 'running'].includes(j.state),
            )"
            :key="j.id"
            class="draft-message"
          >
            <template v-if="j.draft_id"
              ><BookOpen :size="18" /><span>{{
                j.kind === 'fusion' ? '画像融合草案已生成' : '提取规则草案已生成'
              }}</span
              ><button class="text-button" @click="showDraft(j.draft_id!)">
                查看草案<ChevronRight :size="15" /></button
            ></template>
            <p v-else-if="j.error" class="notice">{{ j.error }}</p>
          </div>
        </div>
      </div>
      <div class="composer-area">
        <div v-if="selected.length" class="selection-bar">
          <span><Check :size="16" />已选择 {{ selected.length }} 条候选</span
          ><button class="button primary" :disabled="busy || !!activeJob" @click="fuse">
            <BookOpen :size="16" />融合进我的画像</button
          ><button class="icon-button" aria-label="清空候选选择" @click="selected = []">
            <X :size="18" />
          </button>
        </div>
        <form class="composer" @submit.prevent="send">
          <div class="composer-tabs">
            <button
              type="button"
              :class="{ chosen: intent === 'extract' }"
              :aria-pressed="intent === 'extract'"
              @click="intent = 'extract'"
            >
              <FileText :size="15" />提取资料</button
            ><button
              type="button"
              :class="{ chosen: intent === 'chat' }"
              :aria-pressed="intent === 'chat'"
              @click="intent = 'chat'"
            >
              <MessageSquare :size="15" />聊一聊</button
            ><span class="composer-domain">{{ currentDomain?.name }}</span>
          </div>
          <div v-if="attachments.length && intent === 'extract'" class="attachment-list">
            <div v-for="a in attachments" :key="a.id" class="attachment">
              <button type="button" class="attachment-name" @click="showSource(a.id)">
                <FileText :size="16" /><span>{{ a.title }}</span></button
              ><button
                type="button"
                class="icon-button"
                :aria-label="`不在本次提取中使用 ${a.title}`"
                @click="attachmentIds = attachmentIds.filter((i) => i !== a.id)"
              >
                <X :size="15" />
              </button>
            </div>
          </div>
          <label class="visually-hidden" for="composer">{{
            intent === 'extract' ? '粘贴资料正文' : '输入当前领域的问题'
          }}</label><textarea
            id="composer"
            ref="composer"
            v-model="text"
            :placeholder="
              intent === 'extract'
                ? attachments.length
                  ? '可继续粘贴更多资料，或直接开始提取…'
                  : '粘贴资料，让 Agent 找出值得考虑的内容…'
                : `与${currentDomain?.name || ''} Agent 讨论问题…`
            "
            :maxlength="intent === 'extract' ? 120000 : 16000"
            rows="2"
            @input="resizeInput"
            @keydown="keyboard"
          />
          <details v-if="intent === 'extract'" class="focus-details">
            <summary>补充本次关注点<span v-if="focus"> · 已填写</span></summary>
            <label class="visually-hidden" for="focus">本次提取关注点</label
            ><input
              id="focus"
              v-model="focus"
              maxlength="6000"
              placeholder="例如，保留反例，特别关注适用条件和时间成本"
            />
          </details>
          <div class="composer-bottom">
            <div>
              <button
                type="button"
                class="icon-button"
                title="上传资料"
                aria-label="上传 TXT、Markdown、CSV、DOCX 或文本 PDF"
                :disabled="busy"
                @click="fileInput?.click()"
              >
                <Paperclip :size="20" /></button
              ><input
                ref="fileInput"
                type="file"
                accept=".txt,.md,.markdown,.csv,.docx,.pdf"
                multiple
                class="visually-hidden"
                @change="upload"
              /><button
                v-if="intent === 'extract' && text.trim()"
                type="button"
                class="text-button"
                :disabled="busy"
                @click="saveOnly"
              >
                仅保存资料</button
              ><span v-if="!text && !attachments.length" class="format-hint"
                >文本文档 · 最大 10 MB</span
              >
            </div>
            <button
              v-if="activeJob"
              type="button"
              class="send-button"
              title="停止生成"
              aria-label="停止当前模型处理"
              @click="stopJob"
            >
              <Square :size="17" /></button
            ><button
              v-else
              type="submit"
              class="send-button"
              :disabled="!canSend"
              :title="intent === 'extract' ? '开始提取' : '发送消息'"
              :aria-label="intent === 'extract' ? '开始提取资料' : '发送消息'"
            >
              <ArrowUp :size="21" />
            </button>
          </div>
        </form>
        <div class="composer-disclaimer">
          <span v-if="!modelReady"
            ><button class="text-button" @click="panel = 'settings'">配置模型服务</button
            >后开始语义提取。</span
          ><span v-else>AI 可能有误，请核对原文。只有确认融合后，内容才会进入画像。</span
          ><span class="keyboard-hint">Ctrl + Enter 发送</span>
        </div>
      </div>
    </main>
    <ModalFrame v-if="panel === 'materials'" title="当前对话资料" @close="panel = ''"
      ><p class="panel-intro">这些资料保存在当前对话中，可以核对原文或重新选择提取。</p>
      <div v-for="m in detail?.materials" :key="m.id" class="material-row">
        <button class="panel-row" @click="showSource(m.id)">
          <FileText :size="17" /><span>{{ m.title }}</span
          ><ChevronRight :size="16" />
        </button>
        <p class="small muted">{{ m.coverage.segments }} 段 · {{ m.coverage.characters }} 字符</p>
        <button class="text-button" @click="reuseMaterial(m.id)">
          选择此资料提取<ArrowRight :size="15" />
        </button></div
    ></ModalFrame>
    <ModelSettings v-if="panel === 'settings'" @close="panel = ''" @saved="loadSettings" />
    <ModalFrame
      v-if="panel === 'knowledge'"
      :title="`${currentDomain?.name} · 我的画像`"
      wide
      @close="resetPanels"
    >
      <p v-if="error" role="alert" class="notice">{{ error }}</p>
      <p class="panel-intro">
        这里保存你确认过的理解。每次融合都会保留来源、条件和不确定性，供当前领域的后续对话参考。
      </p>
      <form v-if="editing" class="stack-form" @submit.prevent="saveEdit">
        <h3>编辑知识</h3>
        <label>标题<input v-model="editValue.title" required maxlength="160" /></label
        ><label
          >你的理解<textarea
            v-model="editValue.content"
            required
            maxlength="3000"
            rows="5"
          /></label
        ><label>适用条件<textarea v-model="editValue.conditions" maxlength="1500" rows="2" /></label
        ><label
          >不确定性<textarea v-model="editValue.uncertainty" maxlength="1500" rows="2" />
        </label>
        <div class="button-row">
          <button class="button primary" :disabled="busy">保存修改</button
          ><button type="button" class="button" @click="editing = undefined">取消</button>
        </div>
      </form>
      <template v-else
        ><div v-if="!domainDetail?.knowledge.length" class="panel-empty">
          <BookOpen :size="30" :stroke-width="1.3" />
          <h3>给自己的理解，留一个位置。</h3>
          <p>
            提取资料后，选择有用的候选，点击“融合进我的画像”。确认草案后，第一条知识就会出现在这里。
          </p>
        </div>
        <section v-for="k in domainDetail?.knowledge" :key="k.id" class="knowledge-entry">
          <div class="entry-title">
            <h3>{{ k.title }}</h3>
            <span class="small muted">待实践验证</span>
          </div>
          <RichText :text="k.content" />
          <p v-if="k.conditions" class="small"><strong>适用条件　</strong>{{ k.conditions }}</p>
          <p v-if="k.conflicts" class="small"><strong>保留的冲突　</strong>{{ k.conflicts }}</p>
          <p v-if="k.uncertainty" class="small muted">{{ k.uncertainty }}</p>
          <div class="knowledge-sources">
            <button
              v-for="(s, index) in k.sources"
              :key="index"
              class="source-link"
              @click="showSource(s.evidence.document_id, s.evidence)"
            >
              <Quote :size="14" />{{ s.evidence.document_title }} · 第 {{ s.evidence.ordinal }} 段
            </button>
          </div>
          <div class="button-row">
            <button class="text-button" @click="startEdit(k)"><Pencil :size="14" />编辑</button
            ><button
              v-if="confirmDelete !== k.id"
              class="text-button"
              @click="confirmDelete = k.id"
            >
              <Trash2 :size="14" />移除</button
            ><template v-else
              ><span class="small">移除后保留历史版本</span
              ><button class="button" @click="removeEntry(k.id, 'knowledge')">确认移除</button
              ><button class="text-button" @click="confirmDelete = ''">取消</button></template
            >
          </div>
        </section>
      </template>
      <details v-if="domainDetail?.history.length" class="version-history">
        <summary>知识版本记录 · 当前 v{{ domainDetail.knowledge_revision }}</summary>
        <details v-for="h in [...domainDetail.history].reverse()" :key="h.id">
          <summary>v{{ h.revision }} · {{ h.reason }} · {{ date(h.created_at) }}</summary>
          <div v-for="k in h.entries" :key="k.id" class="history-entry">
            <strong>{{ k.title }}</strong>
            <p>{{ k.content }}</p>
          </div>
        </details>
      </details>
      <div v-if="pendingDrafts.some((d) => d.kind === 'fusion')" class="pending-list">
        <h3>待确认的融合</h3>
        <button
          v-for="d in pendingDrafts.filter((d) => d.kind === 'fusion')"
          :key="d.id"
          class="panel-row"
          @click="showDraft(d.id)"
        >
          <span>{{ d.summary }}</span><ChevronRight :size="17" />
        </button>
      </div>
    </ModalFrame>
    <ModalFrame
      v-if="panel === 'rules'"
      :title="`${currentDomain?.name} · 提取规则`"
      @close="resetPanels"
    >
      <p v-if="error" role="alert" class="notice">{{ error }}</p>
      <p class="panel-intro">
        告诉 Agent 怎样读资料。提取规则与个人知识分开保存，修改需要你确认，不涉及模型权重训练。
      </p>
      <div class="pause-row">
        <div>
          <strong>能力改进{{ domainDetail?.improvement_paused ? '已暂停' : '已开启' }}</strong>
          <p class="small muted">暂停后不生成或启用新规则，已有规则继续有效。</p>
        </div>
        <button class="button" @click="pauseImprovement">
          <Play v-if="domainDetail?.improvement_paused" :size="16" /><Pause v-else :size="16" />{{
            domainDetail?.improvement_paused ? '恢复' : '暂停'
          }}
        </button>
      </div>
      <details class="base-instruction">
        <summary>查看初始领域提取框架</summary>
        <p>{{ domainDetail?.instruction }}</p>
        <p>每条候选保留原文、关联、条件和不确定性，同时保留冲突与反例。没有候选时允许空结果。</p>
      </details>
      <div v-if="pendingDrafts.some((d) => d.kind === 'rule')" class="pending-list">
        <h3>待确认的规则草案</h3>
        <button
          v-for="d in pendingDrafts.filter((d) => d.kind === 'rule')"
          :key="d.id"
          class="panel-row"
          @click="showDraft(d.id)"
        >
          <span>{{ d.summary }}</span><ChevronRight :size="17" />
        </button>
      </div>
      <section class="rule-request">
        <h3>调整关注重点</h3>
        <label for="rule-request" class="small muted"
          >用自然语言描述希望怎样提取，Agent 会生成可审查的草案。</label
        ><textarea
          id="rule-request"
          v-model="ruleRequest"
          rows="3"
          maxlength="6000"
          placeholder="例如，复习方法请同时保留失败条件和所需时间。"
          :disabled="domainDetail?.improvement_paused"
        /><button
          class="button primary"
          :disabled="!ruleRequest.trim() || busy || !!activeJob || domainDetail?.improvement_paused"
          @click="generateRule"
        >
          生成规则草案<ArrowRight :size="16" />
        </button>
      </section>
      <section class="enabled-rules">
        <h3>
          已确认规则 <span class="muted small">v{{ domainDetail?.rule_revision }}</span>
        </h3>
        <p v-if="!domainDetail?.rules.length" class="small muted">
          还没有额外规则。反馈不会自动改变后续提取方式。
        </p>
        <article v-for="r in domainDetail?.rules" :key="r.id">
          <p>{{ r.instruction }}</p>
          <button v-if="confirmDelete !== r.id" class="text-button" @click="confirmDelete = r.id">
            移除规则
          </button>
          <div v-else class="button-row">
            <button class="button" @click="removeEntry(r.id, 'rules')">确认移除</button
            ><button class="text-button" @click="confirmDelete = ''">取消</button>
          </div>
        </article>
      </section>
      <p class="small muted">
        本领域已收到
        {{ domainDetail?.feedback_count || 0 }} 条反馈。三条同类反馈可形成待确认的检查规则草案。
      </p>
      <details v-if="domainDetail?.rule_history.length" class="version-history">
        <summary>查看规则版本记录</summary>
        <article v-for="h in [...domainDetail.rule_history].reverse()" :key="h.id">
          <h4>v{{ h.revision }} · {{ date(h.created_at) }}</h4>
          <p>{{ h.reason }}</p>
          <p v-for="r in h.rules" :key="r.id" class="small muted">{{ r.instruction }}</p>
        </article>
      </details>
    </ModalFrame>
    <ModalFrame v-if="panel === 'source' && source" :title="source.title" wide @close="closeSource">
      <p v-if="error" role="alert" class="notice">{{ error }}</p>
      <p class="small muted">
        规范化原文 · {{ source.coverage.characters.toLocaleString() }} 字符 ·
        {{ source.coverage.segments }} 段
      </p>
      <p v-if="source.source" class="small muted">来源 {{ source.source }}</p>
      <p class="small muted">
        段号和字符位置对应本机规范化文本。PDF 尽量保留页码，排版和表格可能丢失。
      </p>
      <p v-for="warning in source.warnings" :key="warning" class="notice">{{ warning }}</p>
      <div
        v-for="s in source.segments"
        :id="`segment-${s.ordinal}`"
        :key="s.id"
        :class="['source-segment', { highlighted: sourceEvidence?.segment_id === s.id }]"
      >
        <span class="small muted"
          >{{ s.page ? `第 ${s.page} 页 · ` : '' }}第 {{ s.ordinal }} 段</span
        >
        <p>
          {{ sourceParts(s)[0] }}<mark v-if="sourceParts(s)[1]">{{ sourceParts(s)[1] }}</mark
          >{{ sourceParts(s)[2] }}
        </p>
      </div>
      <template #footer
        ><button class="button" @click="downloadSource"><Download :size="16" />下载原文件</button
        ><button class="button primary" @click="reuseMaterial(source!.id)">
          <RotateCcw :size="16" />{{
            source.conversation_id === detail?.id ? '在当前对话提取此资料' : '前往来源对话提取'
          }}
        </button></template
      >
    </ModalFrame>
    <ModalFrame
      v-if="panel === 'draft' && draft"
      :title="draft.kind === 'fusion' ? '确认画像融合' : '确认提取规则改进'"
      wide
      @close="panel = ''"
    >
      <p v-if="error" role="alert" class="notice">{{ error }}</p>
      <p class="panel-intro">{{ draft.summary }}</p>
      <div class="draft-state">
        {{
          draft.state === 'pending'
            ? '待你确认 · 尚未长期写入'
            : draft.state === 'confirmed'
              ? '已确认生效'
              : '已放弃'
        }}
      </div>
      <template v-if="draft.kind === 'fusion'"
        ><p class="small muted">
          仅更新{{ currentDomain?.name }}领域。确认表示采纳这份理解，来源观点仍标记为待实践验证。
        </p>
        <article v-for="(change, i) in draft.changes" :key="i" class="fusion-change">
          <span class="relation-label">{{
            change.action === 'add' ? '新增知识' : '修改已有知识'
          }}</span>
          <h3>{{ change.title }}</h3>
          <details v-if="change.target_id">
            <summary>查看原有认知</summary>
            <p>
              {{
                domainDetail?.knowledge.find((k) => k.id === change.target_id)?.content ||
                '原条目已变化，请重新生成草案。'
              }}
            </p>
          </details>
          <RichText :text="change.content" />
          <dl class="candidate-analysis">
            <div>
              <dt>融合理由</dt>
              <dd>{{ change.rationale }}</dd>
            </div>
            <div v-if="change.conditions">
              <dt>适用条件</dt>
              <dd>{{ change.conditions }}</dd>
            </div>
            <div v-if="change.conflicts">
              <dt>冲突保留</dt>
              <dd>{{ change.conflicts }}</dd>
            </div>
            <div v-if="change.uncertainty">
              <dt>尚待确认</dt>
              <dd>{{ change.uncertainty }}</dd>
            </div>
          </dl>
          <button
            v-for="cid in change.candidate_ids"
            :key="cid"
            class="source-link"
            @click="
              showSource(
                draft!.selected!.find((c) => c.id === cid)!.evidence.document_id,
                draft!.selected!.find((c) => c.id === cid)!.evidence,
              )
            "
          >
            <Quote :size="14" />{{ draft.selected?.find((c) => c.id === cid)?.claim }}
          </button>
        </article></template
      >
      <template v-else
        ><p class="small muted">确认后仅用于{{ currentDomain?.name }}领域的后续提取。</p>
        <div class="rule-draft-text">{{ draft.instruction }}</div>
        <details v-if="draft.examples?.length">
          <summary>相关反馈原因</summary>
          <p v-for="(example, i) in draft.examples" :key="i">{{ example }}</p>
        </details></template
      >
      <template v-if="draft.state === 'pending'" #footer
        ><button class="button" :disabled="busy" @click="dismissDraft">放弃草案</button
        ><button class="button primary" :disabled="busy" @click="confirmDraft">
          <Check :size="16" />{{
            busy ? '正在保存…' : draft.kind === 'fusion' ? '确认融合到当前领域' : '确认启用规则'
          }}
        </button></template
      >
    </ModalFrame>
    <ModalFrame
      v-if="panel === 'feedback' && feedbackTarget"
      title="告诉 Agent 哪些可以改进"
      @close="panel = ''"
    >
      <p v-if="error" role="alert" class="notice">{{ error }}</p>
      <p class="panel-intro">
        {{ feedbackTarget.candidate ? feedbackTarget.candidate.claim : '针对整次提取结果' }}
      </p>
      <form class="stack-form" @submit.prevent="submitFeedback()">
        <label
          >反馈类型<select v-model="feedbackKind">
            <option value="omitted">漏掉了值得考虑的内容</option>
            <option value="misunderstood">误解了原文或我的情况</option>
            <option value="useful">这条内容有用</option>
          </select></label
        ><label
          >补充原因 <span class="muted small">可选</span
          ><textarea
            v-model="feedbackReason"
            rows="4"
            maxlength="2000"
            placeholder="可以指出具体原文、缺失条件或误解之处。"
          />
        </label>
        <p class="small muted">
          反馈留在当前领域。重复反馈可以形成改进草案，由你确认后再启用。若希望立即补充或重提取，请继续在对话中说明。
        </p>
        <button class="button primary" :disabled="busy">保存反馈</button>
      </form>
    </ModalFrame>
    <ModalFrame v-if="panel === 'rename'" title="重命名对话" @close="panel = ''"
      ><form class="stack-form" @submit.prevent="saveRename">
        <label>对话名称<input v-model="rename" maxlength="80" required /></label
        ><button class="button primary">保存名称</button>
      </form></ModalFrame
    >
  </div>
</template>
