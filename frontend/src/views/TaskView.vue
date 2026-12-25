<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  Plus,
  FileText,
  Sparkles,
  Check,
  ArrowRight,
  X,
  Download,
  Trash2,
  History as HistoryIcon,
  SlidersHorizontal,
  Layers3,
  Upload,
  LoaderCircle,
  RefreshCw,
  FolderOpen,
  Search,
  CircleCheck,
} from 'lucide-vue-next'
import { request, requestBlob, uploadForm } from '../shared/api/http'
import { changed, judgmentLabel, notify, report, saveBlob, statuses, categories } from '../state'
import { relativeTime } from '../shared/format/time'
import ConfirmDialog from '../shared/ui/ConfirmDialog.vue'
import EmptyState from '../shared/ui/EmptyState.vue'
import CandidateCard from '../components/CandidateCard.vue'
import type { Candidate, Document, History, Preview, Profile, Proposal, Task } from '../types'
const route = useRoute(),
  router = useRouter(),
  id = String(route.params.id)
const task = ref<Task>(),
  error = ref(false),
  loading = ref(true),
  tab = ref('review'),
  filter = ref('all'),
  runFilter = ref('latest'),
  selection = ref<string[]>([]),
  busy = ref(false),
  importOpen = ref(false),
  importTab = ref('text'),
  uploadProgress = ref(0)
const text = ref({ title: '', text: '', source: '' }),
  file = ref<File>(),
  preview = ref<Preview>(),
  consentOpen = ref(false),
  consent = ref(false),
  deleteOpen = ref(false),
  source = ref<Document>(),
  sourceQuote = ref<Candidate>(),
  sourceLoading = ref(false),
  history = ref<History[]>([])
const comparison = ref<{
    profiles: Profile[]
    candidates: Candidate[]
    guidance: string
    experiment: string
  }>(),
  proposal = ref<Proposal>(),
  confirmOpen = ref(false),
  verifiedAck = ref(false)
const form = ref({ title: '', content: '', conditions: '', status: 'hypothesis' })
let active = true,
  sequence = 0,
  poll: ReturnType<typeof setTimeout>,
  sourceSequence = 0
const running = computed(() =>
  task.value?.runs.find((r) => ['queued', 'running'].includes(r.state)),
)
const currentCandidates = computed(() => {
  const all = task.value?.candidates || []
  return runFilter.value === 'all'
    ? all
    : all.filter((c) => c.run_id === task.value?.runs.find((r) => r.state === 'succeeded')?.id)
})
const filtered = computed(() =>
  currentCandidates.value.filter(
    (c) =>
      filter.value === 'all' ||
      (filter.value === 'pending' ? !c.judgment?.status : c.judgment?.status === filter.value),
  ),
)
const reviewed = computed(() => currentCandidates.value.filter((c) => c.judgment?.status).length)
const chosen = computed(
  () => task.value?.candidates.filter((c) => selection.value.includes(c.id)) || [],
)
const validImport = computed(() =>
  importTab.value === 'text' ? !!text.value.title.trim() && !!text.value.text.trim() : !!file.value,
)
async function load(silent = false) {
  const seq = ++sequence
  try {
    const data = await request<Task>('/tasks/' + id)
    if (!active || seq !== sequence) return
    task.value = data
    error.value = false
    selection.value = selection.value.filter((x) => data.candidates.some((c) => c.id === x))
    clearTimeout(poll)
    if (data.runs.some((r) => ['queued', 'running'].includes(r.state)))
      poll = setTimeout(() => load(true), 1400)
  } catch (e) {
    if (active) {
      error.value = true
      if (!silent) report(e)
    }
  } finally {
    if (active) loading.value = false
  }
}
onMounted(() => load())
onUnmounted(() => {
  active = false
  clearTimeout(poll)
})
function select(cid: string) {
  comparison.value = undefined
  if (selection.value.includes(cid)) selection.value = selection.value.filter((x) => x !== cid)
  else if (selection.value.length < 8) selection.value.push(cid)
  else notify('一次最多对照 8 条候选。', true)
}
function clearSelection() {
  selection.value = []
  comparison.value = undefined
}
function updated(c: Candidate) {
  if (!task.value) return
  const index = task.value.candidates.findIndex((x) => x.id === c.id)
  task.value.candidates[index] = c
  comparison.value = undefined
  changed()
}
async function importMaterial() {
  if (!validImport.value) return
  busy.value = true
  try {
    if (importTab.value === 'text') await request('/tasks/' + id + '/texts', { body: text.value })
    else {
      const body = new FormData()
      body.append('file', file.value!)
      await uploadForm('/tasks/' + id + '/files', body, {
        onProgress: (v) => (uploadProgress.value = v),
        timeoutMs: 45000,
      })
    }
    text.value = { title: '', text: '', source: '' }
    file.value = undefined
    importOpen.value = false
    notify('资料已保存，可查看原文或开始提取。')
    await load()
    changed()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
    uploadProgress.value = 0
  }
}
function chooseFile(event: Event) {
  const value = (event.target as HTMLInputElement).files?.[0]
  if (value && value.size > 10 * 1024 * 1024) {
    notify('单个文件不能超过 10 MB。', true)
    ;(event.target as HTMLInputElement).value = ''
    return
  }
  file.value = value
}
async function start() {
  busy.value = true
  try {
    preview.value = await request<Preview>('/tasks/' + id + '/analysis-preview')
    if (preview.value.mode === 'api') {
      consent.value = false
      consentOpen.value = true
    } else await submitRun()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function submitRun() {
  busy.value = true
  try {
    await request('/tasks/' + id + '/runs', {
      body: {
        request_id: crypto.randomUUID(),
        consent: preview.value?.mode === 'api' && consent.value,
        preview_digest: preview.value?.digest || '',
      },
    })
    consentOpen.value = false
    notify('已开始提取，可继续查看资料。')
    await load()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function cancelRun() {
  if (!running.value) return
  try {
    await request('/runs/' + running.value.id + '/cancel', { body: {} })
    notify('已取消，迟到的结果不会写入。')
    await load()
  } catch (e) {
    report(e)
  }
}
async function showDocument(docId: string, candidate?: Candidate) {
  const seq = ++sourceSequence
  sourceLoading.value = true
  source.value = undefined
  sourceQuote.value = candidate
  try {
    const data = await request<Document>('/documents/' + docId)
    if (!active || seq !== sourceSequence) return
    source.value = data
    await nextTick()
    if (candidate)
      document
        .getElementById('seg-' + candidate.segment_id)
        ?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  } catch (e) {
    report(e)
  } finally {
    if (active && seq === sourceSequence) sourceLoading.value = false
  }
}
function closeSource() {
  sourceSequence++
  source.value = undefined
  sourceLoading.value = false
  sourceQuote.value = undefined
}
function splitQuote(text: string, segmentId: string) {
  const q = sourceQuote.value
  if (!q || q.segment_id !== segmentId) return [text, '', '']
  const i = text.indexOf(q.evidence.quote)
  return i < 0
    ? [text, '', '']
    : [text.slice(0, i), q.evidence.quote, text.slice(i + q.evidence.quote.length)]
}
async function download(d: Document) {
  try {
    saveBlob(await requestBlob('/documents/' + d.id + '/download'), d.filename)
  } catch (e) {
    report(e)
  }
}
const deleteDocumentId = ref('')
async function deleteDocument() {
  try {
    await request('/documents/' + deleteDocumentId.value, { method: 'DELETE' })
    deleteDocumentId.value = ''
    await load()
    changed()
    notify('资料已删除。')
  } catch (e) {
    report(e)
  }
}
async function removeTask() {
  busy.value = true
  try {
    await request('/tasks/' + id, { method: 'DELETE' })
    changed()
    notify('任务及所属原文件已删除。已确认的经验保留摘录快照。')
    router.push('/tasks')
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function compare() {
  busy.value = true
  try {
    comparison.value = await request('/tasks/' + id + '/compare', {
      body: { candidate_ids: selection.value },
    })
    form.value.title = ''
    form.value.content = chosen.value.map((c) => c.judgment?.correction || c.claim).join('\n\n')
    form.value.conditions = ''
    tab.value = 'compare'
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function createProposal() {
  busy.value = true
  try {
    proposal.value = await request<Proposal>('/tasks/' + id + '/proposals', {
      body: { candidate_ids: selection.value, ...form.value },
    })
    verifiedAck.value = false
    confirmOpen.value = true
    await load()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function confirmProposal() {
  if (!proposal.value) return
  busy.value = true
  try {
    const experience = await request<{ id: string }>(
      '/proposals/' + proposal.value.id + '/confirm',
      {
        body: {
          expected_revision: proposal.value.revision,
          profile_revision: proposal.value.profile_revision,
          request_id: crypto.randomUUID(),
          verified_ack: verifiedAck.value,
        },
      },
    )
    confirmOpen.value = false
    notify('已由你确认保存，画像未自动修改。')
    changed()
    router.push('/experiences/' + experience.id)
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
function resume(p: Proposal) {
  proposal.value = p
  verifiedAck.value = false
  confirmOpen.value = true
}
async function showTab(value: string) {
  tab.value = value
  if (value === 'history') {
    try {
      history.value = await request<History[]>('/tasks/' + id + '/history')
    } catch (e) {
      report(e)
    }
  }
}
const eventNames: Record<string, string> = {
  task_created: '建立任务',
  document_added: '导入资料',
  document_deleted: '删除资料',
  analysis_accepted: '提交提取',
  analysis_succeeded: '提取完成',
  analysis_failed: '提取失败',
  analysis_cancelled: '取消提取',
  analysis_recovered: '恢复中断任务',
  judgment_saved: '保存判断',
  proposal_created: '生成经验草案',
  experience_confirmed: '确认保存经验',
  validation_added: '添加实践记录',
  experience_updated: '修改经验',
  experience_deleted: '删除经验',
}
</script>
<template>
  <div class="page task-page">
    <RouterLink to="/tasks" class="back-link"><ArrowLeft :size="15" />所有审阅任务</RouterLink>
    <div v-if="loading" class="loading-box">正在打开任务…</div>
    <div v-else-if="error || !task" class="error-box">
      任务读取失败或已删除。<button class="text-link" @click="load()">重新加载</button>
    </div>
    <template v-else>
      <div class="page-heading task-heading">
        <div>
          <div class="row">
            <span class="tag">{{
              task.is_demo ? '原创示例 · 学习方法' : '个人资料审阅'
            }}</span><span class="muted small-text">{{ relativeTime(task.created_at) }}建立</span>
          </div>
          <h1>{{ task.title }}</h1>
          <p class="lead task-current-question">{{ task.question }}</p>
        </div>
        <button
          class="icon-button danger-text"
          aria-label="删除任务"
          :disabled="!!running"
          @click="deleteOpen = true"
        >
          <Trash2 :size="18" />
        </button>
      </div>
      <p v-if="task.context" class="task-context">{{ task.context }}</p>
      <div class="task-workflow">
        <div class="step complete">
          <span><Check :size="13" /></span>明确问题
        </div>
        <i />
        <div class="step" :class="{ complete: task.documents.length }"><span>2</span>提供资料</div>
        <i />
        <div class="step" :class="{ complete: task.candidates.length }">
          <span>3</span>审阅与对照
        </div>
        <i />
        <div
          class="step"
          :class="{ complete: task.proposals.some((p) => p.state === 'confirmed') }"
        >
          <span>4</span>确认与验证
        </div>
      </div>
      <div class="task-layout">
        <aside class="source-sidebar panel">
          <div class="section-heading">
            <h2>
              任务资料<span class="count">{{ task.documents.length }}</span>
            </h2>
            <button
              class="icon-button"
              aria-label="添加资料"
              :disabled="task.documents.length >= 10"
              @click="importOpen = true"
            >
              <Plus :size="19" />
            </button>
          </div>
          <p class="small-text muted">手动提供，保留原文。</p>
          <div class="document-list">
            <div v-for="d in task.documents" :key="d.id" class="document-item">
              <button class="document-open" @click="showDocument(d.id)">
                <span class="doc-icon"><FileText :size="20" /></span
                ><span
                  ><strong>{{ d.title }}</strong
                  ><small
                    >{{ d.kind.toUpperCase() }} ·
                    {{ d.coverage.characters.toLocaleString() }} 字符</small
                  ></span
                >
              </button>
              <div class="document-actions">
                <button class="text-link" @click="showDocument(d.id)">查看原文</button
                ><button class="icon-button" aria-label="下载原文件" @click="download(d)">
                  <Download :size="13" /></button
                ><button
                  class="icon-button danger-text"
                  aria-label="删除资料"
                  :disabled="!!task.runs.length"
                  title="提取后保留引用，需删除整个任务以移除原文件"
                  @click="deleteDocumentId = d.id"
                >
                  <Trash2 :size="13" />
                </button>
              </div>
            </div>
          </div>
          <button
            class="button upload-button"
            :disabled="task.documents.length >= 10"
            @click="importOpen = true"
          >
            <Upload :size="16" />导入资料
          </button>
          <p class="file-help">TXT、MD、CSV、DOCX、文字型 PDF<br />单份 ≤ 10 MB · 最多 10 份</p>
          <div class="source-context">
            <SlidersHorizontal :size="17" />
            <div>
              <strong>带上你的画像</strong>
              <p>每次提取冻结当时的画像，<br />作为这次思考的上下文。</p>
              <RouterLink to="/profile" class="text-link"
                >查看画像<ArrowRight :size="13"
              /></RouterLink>
            </div>
          </div>
          <div class="source-privacy">
            <span class="online-dot" />默认本地处理<br /><small
              >使用云端前，始终征求你的确认。</small
            >
          </div>
        </aside>
        <section class="review-main">
          <div class="review-toolbar">
            <div class="tabs">
              <button :class="{ active: tab === 'review' }" @click="showTab('review')">
                候选审阅<span>{{ currentCandidates.length }}</span></button
              ><button :class="{ active: tab === 'compare' }" @click="showTab('compare')">
                方法对照</button
              ><button :class="{ active: tab === 'history' }" @click="showTab('history')">
                变更记录
              </button>
            </div>
            <button
              v-if="!running"
              class="button primary small"
              :disabled="busy || !task.documents.length"
              @click="start"
            >
              <Sparkles :size="15" />{{ task.runs.length ? '重新提取' : '提取候选' }}</button
            ><button v-else class="button small" @click="cancelRun">
              <X :size="15" />取消提取
            </button>
          </div>
          <div v-if="running" class="notice">
            <LoaderCircle :size="18" class="spin" />
            <p>
              {{ running.mode === 'local' ? '正在进行本地规则取样…' : '模型正在阅读资料…' }}
              可以继续浏览，提取完成后自动更新。
            </p>
          </div>
          <div v-else-if="task.runs[0]?.state === 'failed'" class="error-box">
            {{ task.runs[0].error }} 既往候选和判断仍然保留。
          </div>
          <div v-else-if="task.runs[0]?.state === 'cancelled'" class="notice subtle">
            最近一次提取已取消。此前结果保留。
          </div>
          <template v-if="tab === 'review'"
            ><div v-if="currentCandidates.length" class="review-filter">
              <div class="row">
                <button :class="{ active: filter === 'all' }" @click="filter = 'all'">全部</button
                ><button :class="{ active: filter === 'pending' }" @click="filter = 'pending'">
                  待审阅</button
                ><select v-model="runFilter" aria-label="候选批次">
                  <option value="latest">最近成功批次</option>
                  <option value="all">全部历史批次</option>
                </select>
              </div>
              <span>{{ reviewed }} / {{ currentCandidates.length }} 已审阅</span>
            </div>
            <div
              class="notice subtle compact"
              v-if="currentCandidates.some((c) => c.mode === 'local')"
            >
              <p>规则模式仅按段落取样，关联与提取质量待验证。请核对原文，自主判断。</p>
            </div>
            <EmptyState
              v-if="!currentCandidates.length && !running"
              :icon="Search"
              :title="
                task.runs[0]?.state === 'succeeded' ? '本次没有可展示的候选' : '让资料围绕问题展开'
              "
              description="添加资料后点击“提取候选”，再逐条核对原文、留下你的判断。" /><EmptyState
              v-else-if="!filtered.length && !running"
              :icon="CircleCheck"
              title="这一页的候选都处理好了"
              description="可以切回全部查看，或选择候选继续方法对照。" /><CandidateCard
              v-for="(c, index) in filtered"
              :key="c.id"
              :candidate="c"
              :index="index + 1"
              :selected="selection.includes(c.id)"
              @select="select"
              @source="(c) => showDocument(c.evidence.document_id, c)"
              @updated="updated" />
            <div v-if="task.proposals.some((p) => p.state === 'draft')" class="panel draft-list">
              <h3>待确认的草案</h3>
              <button
                v-for="p in task.proposals.filter((p) => p.state === 'draft')"
                :key="p.id"
                class="draft-item"
                @click="resume(p)"
              >
                <span
                  >{{ p.title }}<small>{{ statuses[p.status] }}</small></span
                ><ArrowRight :size="16" />
              </button></div
          ></template>
          <template v-if="tab === 'compare'"
            ><EmptyState
              v-if="!comparison"
              :icon="Layers3"
              title="把外部观点，放在自己的方法旁边"
              description="先在候选卡片左上角勾选 1–8 条内容，再点击底部的“对照所选”。" /><template
              v-else
              ><div class="notice subtle">
                <p>
                  {{ comparison.guidance }}
                  不同批次的画像分别保留。这里提供结构化对照，尚未进行模型语义比较。
                </p>
              </div>
              <div class="comparison-grid">
                <section class="panel">
                  <h2>当时的个人方法</h2>
                  <div v-for="p in comparison.profiles" :key="p.revision">
                    <span class="tag">画像 v{{ p.revision }}</span>
                    <div v-for="e in p.entries" :key="e.id" class="comparison-entry">
                      <span>{{ categories[e.category] }} {{ e.is_demo ? '· 示例' : '' }}</span>
                      <p>{{ e.content }}</p>
                    </div>
                  </div>
                </section>
                <section class="panel">
                  <h2>所选外部观点</h2>
                  <div v-for="c in comparison.candidates" :key="c.id" class="comparison-entry">
                    <span>{{ judgmentLabel(c.judgment?.status) }}</span>
                    <p>{{ c.judgment?.correction || c.claim }}</p>
                    <small>{{ c.conditions }}</small><button
                      class="source-link"
                      @click="showDocument(c.evidence.document_id, c)"
                    >
                      核对依据<ArrowRight :size="12" />
                    </button>
                  </div>
                </section>
              </div>
              <section class="panel integration-form">
                <div class="section-heading">
                  <h2>写下你的整合方案</h2>
                  <span class="tag">由你编辑与确认</span>
                </div>
                <p class="muted small-text">{{ comparison.experiment }}</p>
                <label
                  >经验标题<input
                    v-model="form.title"
                    maxlength="160"
                    placeholder="用一句话概括你想保留的内容" /></label
                ><label
                  >我准备怎样理解或运用<textarea
                    v-model="form.content"
                    rows="5"
                    maxlength="5000"
                    placeholder="保留了什么，改变了什么，还需要核实什么？"
                  /></label
                ><label
                  >适用条件与限制<textarea
                    v-model="form.conditions"
                    rows="2"
                    maxlength="2000"
                    placeholder="在哪些情境适用？有哪些反例或限制？"
                  /></label
                ><label
                  >保存状态<select v-model="form.status">
                    <option v-for="(s, k) in statuses" :value="k" :key="k">{{ s }}</option>
                  </select></label
                >
                <div class="notice warning" v-if="chosen.some((c) => !c.judgment?.status)">
                  所选候选尚有未保存的判断，请先回到审阅页逐条判断。
                </div>
                <div class="row end">
                  <button
                    class="button primary"
                    :disabled="
                      busy ||
                      !form.title.trim() ||
                      !form.content.trim() ||
                      chosen.some((c) => !c.judgment?.status)
                    "
                    @click="createProposal"
                  >
                    生成待确认草案<ArrowRight :size="16" />
                  </button>
                </div></section></template
          ></template>
          <section v-if="tab === 'history'" class="panel">
            <div class="section-heading">
              <h2>思考与修改的轨迹</h2>
              <HistoryIcon :size="18" class="muted" />
            </div>
            <div v-if="!history.length" class="empty-caption">暂无变更记录。</div>
            <ol class="timeline">
              <li v-for="event in history" :key="event.id">
                <span class="timeline-dot" />
                <div>
                  <strong>{{ eventNames[event.kind] || event.kind }}</strong><time>{{
                    relativeTime(event.created_at)
                  }}</time>
                  <p v-if="event.data.title">{{ event.data.title }}</p>
                  <p v-if="event.data.status">{{ judgmentLabel(String(event.data.status)) }}</p>
                  <p v-if="event.data.reason" class="muted">{{ event.data.reason }}</p>
                  <p v-if="event.data.correction" class="muted">
                    纠正记录 · {{ event.data.correction }}
                  </p>
                </div>
              </li>
            </ol>
          </section>
        </section>
      </div>
      <div v-if="selection.length" class="selection-bar">
        <div>
          <span class="selection-count">{{ selection.length }}</span>条已选择<button
            class="text-link muted"
            @click="clearSelection"
          >
            清空
          </button>
        </div>
        <button class="button primary" :disabled="busy" @click="compare">
          对照所选<ArrowRight :size="16" />
        </button>
      </div>
    </template>
    <ConfirmDialog
      :open="importOpen"
      title="把资料放进来"
      confirm-text="保存资料"
      :busy="busy"
      :disabled="!validImport"
      wide
      @cancel="importOpen = false"
      @confirm="importMaterial"
      ><div class="tabs import-tabs">
        <button :class="{ active: importTab === 'text' }" @click="importTab = 'text'">
          粘贴文本</button
        ><button :class="{ active: importTab === 'file' }" @click="importTab = 'file'">
          上传文件
        </button>
      </div>
      <template v-if="importTab === 'text'"
        ><label
          >资料名称<input
            v-model="text.title"
            maxlength="160"
            placeholder="给这份资料一个清晰的名字" /></label
        ><label
          >来源说明 <span class="muted">可选</span
          ><input
            v-model="text.source"
            maxlength="1000"
            placeholder="作者、网址或个人备注，系统不会自动访问链接" /></label
        ><label
          >正文<textarea
            v-model="text.text"
            rows="8"
            maxlength="120000"
            placeholder="粘贴你已收集到的资料…"
          />
        </label>
        <p class="small-text muted">
          {{ text.text.length.toLocaleString() }} / 120,000 字符
        </p></template
      ><template v-else
        ><label class="file-picker"
          ><Upload :size="30" /><strong>{{ file?.name || '点击选择一份资料' }}</strong
          ><span>TXT、MD、CSV、DOCX、文字型 PDF，≤ 10 MB</span
          ><input type="file" accept=".txt,.md,.csv,.docx,.pdf" @change="chooseFile"
        /></label>
        <p class="small-text muted">不支持扫描 PDF、图片和音视频，解析失败时会明确提示。</p>
        <p v-if="busy">
          {{
            uploadProgress < 1
              ? '正在上传 ' + Math.round(uploadProgress * 100) + '%'
              : '正在解析，请稍候…'
          }}
        </p></template
      ></ConfirmDialog
    >
    <ConfirmDialog
      :open="consentOpen"
      title="确认本次云端发送"
      confirm-text="确认发送并提取"
      :busy="busy"
      :disabled="!consent"
      wide
      @cancel="consentOpen = false"
      @confirm="submitRun"
      ><template v-if="preview"
        ><div class="outbound-destination">
          <strong>{{ preview.destination }}</strong><span>{{ preview.model }}</span>
        </div>
        <p>{{ preview.scope }}</p>
        <ul>
          <li v-for="d in preview.documents" :key="d.id">
            {{ d.title }} · {{ d.characters.toLocaleString() }} 字符
          </li>
          <li>画像 v{{ preview.profile_revision }} · {{ preview.profile_entries }} 条</li>
          <li>允许后续使用的反馈 · {{ preview.feedback_count }} 条</li>
        </ul>
        <p class="small-text muted">
          输入总量约 {{ preview.payload_characters.toLocaleString() }} 字符，基础版上限 60,000
          字符。 输出最多 6,000 tokens，本次仅请求一次。
        </p>
        <p>服务商可能按请求计费。取消不能保证撤回已发送的数据。请确认该服务的隐私政策。</p>
        <label class="check-label consent-check"
          ><input type="checkbox" v-model="consent" />我同意将上述范围发送给所配置的服务商</label
        ></template
      ></ConfirmDialog
    >
    <ConfirmDialog
      :open="confirmOpen"
      title="这条经验，由你确认"
      confirm-text="确认保存到个人经验"
      :busy="busy"
      :disabled="proposal?.status === 'verified' && !verifiedAck"
      wide
      @cancel="confirmOpen = false"
      @confirm="confirmProposal"
      ><template v-if="proposal"
        ><span class="tag">{{ statuses[proposal.status] }}</span>
        <h3 class="proposal-title">{{ proposal.title }}</h3>
        <p class="pre-wrap">{{ proposal.content }}</p>
        <p v-if="proposal.conditions" class="notice subtle">{{ proposal.conditions }}</p>
        <p class="muted small-text">
          保留 {{ proposal.candidates.length }} 条候选及引用快照，使用画像 v{{
            proposal.profile_revision
          }}。本操作不会自动更新画像。
        </p>
        <label v-if="proposal.status === 'verified'" class="check-label consent-check"
          ><input
            type="checkbox"
            v-model="verifiedAck"
          />我已经亲自实践，并确认这是在所述范围内成立的经验</label
        ></template
      ></ConfirmDialog
    >
    <ConfirmDialog
      :open="deleteOpen"
      title="删除这个审阅任务？"
      confirm-text="删除任务和原文件"
      danger
      :busy="busy"
      @cancel="deleteOpen = false"
      @confirm="removeTask"
      ><p>
        任务、原始资料、候选、判断与任务历史将被删除，无法在界面中撤销。已确认的经验保留摘录快照。
      </p></ConfirmDialog
    >
    <ConfirmDialog
      :open="!!deleteDocumentId"
      title="删除这份资料？"
      confirm-text="删除资料"
      danger
      @cancel="deleteDocumentId = ''"
      @confirm="deleteDocument"
      ><p>原始文件与规范化正文将一起删除，无法撤销。</p></ConfirmDialog
    >
    <div v-if="source || sourceLoading" class="drawer-backdrop" @click.self="closeSource">
      <aside class="drawer source-drawer" aria-label="原文核对">
        <div class="section-heading">
          <div>
            <span class="eyebrow">SOURCE EVIDENCE</span>
            <h2>{{ source?.title || '正在读取原文…' }}</h2>
          </div>
          <button class="icon-button" aria-label="关闭原文" @click="closeSource">
            <X :size="20" />
          </button>
        </div>
        <template v-if="source"
          ><div class="row spaced">
            <span class="small-text muted"
              >{{ source.kind.toUpperCase() }} ·
              {{ source.coverage.characters.toLocaleString() }} 字符 · 已解析支持范围内正文</span
            ><button class="text-link" @click="download(source)">
              <Download :size="14" />下载原文件
            </button>
          </div>
          <p v-if="source.source" class="source-note">来源说明 · {{ source.source }}</p>
          <div v-for="warning in source.warnings" :key="warning" class="notice warning small-text">
            {{ warning }}
          </div>
          <div
            v-for="segment in source.segments"
            :key="segment.id"
            :id="'seg-' + segment.id"
            class="source-segment"
            :class="{ highlighted: sourceQuote?.segment_id === segment.id }"
          >
            <span class="segment-label"
              >{{ segment.page ? '第 ' + segment.page + ' 页 · ' : '' }}段落
              {{ segment.ordinal }}</span
            >
            <p>
              {{ splitQuote(segment.text, segment.id)[0]
              }}<mark v-if="splitQuote(segment.text, segment.id)[1]">{{
                splitQuote(segment.text, segment.id)[1]
              }}</mark
              >{{ splitQuote(segment.text, segment.id)[2] }}
            </p>
          </div></template
        >
      </aside>
    </div>
  </div>
</template>
