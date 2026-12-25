<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowUpRight,
  ArrowRight,
  Plus,
  FileText,
  Clock3,
  Layers3,
  BookOpen,
  Lightbulb,
  Search,
  ArrowDownToLine,
  CircleCheck,
  FolderOpen,
} from 'lucide-vue-next'
import { request } from '../shared/api/http'
import { report } from '../state'
import type { Task, Experience } from '../types'
import { relativeTime, todayLabel } from '../shared/format/time'
import EmptyState from '../shared/ui/EmptyState.vue'
const emit = defineEmits<{ create: [] }>(),
  route = useRoute()
const tasks = ref<Task[]>([]),
  experiences = ref<Experience[]>([]),
  loading = ref(true),
  failed = ref(false),
  search = ref(''),
  filter = ref('all')
const listing = computed(() => route.path === '/tasks')
const pending = computed(() =>
  tasks.value.reduce((n, t) => n + t.candidate_count - t.reviewed_count, 0),
)
const documents = computed(() => tasks.value.reduce((n, t) => n + t.document_count, 0))
const filtered = computed(() =>
  tasks.value
    .filter((t) => (t.title + t.question).includes(search.value))
    .filter((t) => filter.value !== 'pending' || t.candidate_count > t.reviewed_count),
)
async function load() {
  loading.value = true
  failed.value = false
  try {
    ;[tasks.value, experiences.value] = await Promise.all([
      request<Task[]>('/tasks'),
      request<Experience[]>('/experiences'),
    ])
  } catch (e) {
    failed.value = true
    report(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>
<template>
  <div class="page dashboard">
    <div class="page-heading">
      <div>
        <div class="eyebrow">
          {{ listing ? 'REVIEW COLLECTION' : todayLabel() + ' · PERSONAL WORKSPACE' }}
        </div>
        <h1>{{ listing ? '每一次判断，都有来处。' : '让信息，成为你的判断。' }}</h1>
        <p class="lead">
          {{
            listing
              ? '围绕具体问题组织资料，保留思考和选择的过程。'
              : '从资料中发现线索，在思考中形成自己的方法。'
          }}
        </p>
      </div>
      <button v-if="listing" class="button primary" @click="emit('create')">
        <Plus :size="17" />新建任务</button
      ><span v-else class="quiet-mark">少一点干扰，多一点清楚。</span>
    </div>
    <section v-if="!listing" class="welcome-card">
      <div class="welcome-copy">
        <span class="tag dark-tag"><span class="small-square" />由问题开始</span>
        <h2>好的决策，<br />从一个好问题开始。</h2>
        <p>带上你的资料和疑问，发现值得考虑的观点。<br />核对依据，再决定什么对你有用。</p>
        <button class="button cream" @click="emit('create')">
          开始一次新的审阅<ArrowUpRight :size="17" />
        </button>
      </div>
      <div class="welcome-visual" aria-hidden="true">
        <div class="orb orb-one" />
        <div class="orb orb-two" />
        <div class="visual-document">
          <div class="row"><FileText :size="18" /><span>外部资料</span></div>
          <i /><i /><i class="short" />
        </div>
        <div class="visual-connector"><span /><ArrowRight :size="19" /><span /></div>
        <div class="visual-judgment">
          <div class="row">
            <span class="visual-check"><CircleCheck :size="18" /></span><span>我的判断</span>
          </div>
          <strong>值得思考，也值得验证。</strong>
          <div class="visual-chips"><span>有据可查</span><span>由我确认</span></div>
        </div>
        <span class="visual-caption">INFORMATION → INSIGHT → EXPERIENCE</span>
      </div>
    </section>
    <div v-if="!listing" class="stats-grid">
      <div class="stat">
        <span class="stat-icon sage"><Layers3 :size="20" /></span>
        <div>
          <span>进行中的审阅</span
          ><strong>{{ loading ? '—' : tasks.length }}<small>个任务</small></strong>
        </div>
      </div>
      <div class="stat">
        <span class="stat-icon sand"><Clock3 :size="20" /></span>
        <div>
          <span>等待你的判断</span
          ><strong>{{ loading ? '—' : pending }}<small>条候选</small></strong>
        </div>
      </div>
      <div class="stat">
        <span class="stat-icon blue"><BookOpen :size="20" /></span>
        <div>
          <span>已保存的经验</span
          ><strong>{{ loading ? '—' : experiences.length }}<small>条记录</small></strong>
        </div>
      </div>
      <div class="stat">
        <span class="stat-icon neutral"><FileText :size="20" /></span>
        <div>
          <span>已导入的资料</span
          ><strong>{{ loading ? '—' : documents }}<small>份资料</small></strong>
        </div>
      </div>
    </div>
    <div class="dashboard-columns" :class="{ 'full-width': listing }">
      <section class="task-section">
        <div class="section-heading">
          <div>
            <h2>
              {{ listing ? '全部审阅任务' : '继续你的思考'
              }}<span class="count">{{ tasks.length }}</span>
            </h2>
            <p v-if="!listing">把还没想清楚的，慢慢想清楚。</p>
          </div>
          <RouterLink v-if="!listing" to="/tasks" class="text-link"
            >全部任务<ArrowRight :size="15"
          /></RouterLink>
        </div>
        <div v-if="listing" class="filter-bar">
          <div class="tabs">
            <button :class="{ active: filter === 'all' }" @click="filter = 'all'">全部任务</button
            ><button :class="{ active: filter === 'pending' }" @click="filter = 'pending'">
              有待审阅
            </button>
          </div>
          <div class="search-field">
            <Search :size="16" /><input
              v-model="search"
              placeholder="搜索任务"
              aria-label="搜索任务"
            />
          </div>
        </div>
        <div v-if="loading" class="loading-box">正在读取本机记录…</div>
        <div v-else-if="failed" class="error-box">
          任务读取失败。<button class="text-link" @click="load">重新加载</button>
        </div>
        <div v-else-if="!filtered.length">
          <EmptyState
            :icon="FolderOpen"
            title="这里还有空间，留给下一个问题"
            description="建立一个审阅任务，再导入与你的问题有关的资料。"
            ><button class="button primary" @click="emit('create')">新建任务</button></EmptyState
          >
        </div>
        <div v-else class="task-list">
          <RouterLink
            v-for="t in listing ? filtered : filtered.slice(0, 4)"
            :key="t.id"
            :to="'/tasks/' + t.id"
            class="task-card"
            ><div class="task-card-top">
              <span class="tag"
                ><span class="small-square" />{{ t.is_demo ? '示例 · 学习方法' : '资料审阅' }}</span
              ><span class="task-state" :class="{ pending: t.candidate_count > t.reviewed_count }"
                ><i />{{
                  !t.candidate_count
                    ? '待提取'
                    : t.candidate_count > t.reviewed_count
                      ? '待审阅'
                      : '已审阅'
                }}</span
              >
            </div>
            <h3>{{ t.title }}<ArrowUpRight :size="19" /></h3>
            <p class="task-question">{{ t.question }}</p>
            <div class="task-meta">
              <span><FileText :size="14" />{{ t.document_count }} 份资料</span
              ><span
                ><Layers3 :size="14" />{{ t.reviewed_count }} / {{ t.candidate_count }} 已审阅</span
              ><time>{{ relativeTime(t.updated_at) }}</time>
            </div>
            <div v-if="t.candidate_count" class="progress-track">
              <i :style="{ width: (t.reviewed_count / t.candidate_count) * 100 + '%' }" /></div
          ></RouterLink>
        </div>
        <button v-if="!listing" class="new-task-tile" @click="emit('create')">
          <Plus :size="18" />把下一个问题，放进决策箱
        </button>
      </section>
      <aside v-if="!listing" class="dashboard-aside">
        <section class="workflow-card">
          <span class="eyebrow">A THOUGHTFUL PROCESS</span>
          <h2>信息如何成为经验</h2>
          <ol class="workflow-steps">
            <li>
              <span><ArrowDownToLine :size="17" /></span>
              <div>
                <strong>带着问题，导入资料</strong>
                <p>文本、文档和文字型 PDF</p>
              </div>
            </li>
            <li>
              <span><Search :size="17" /></span>
              <div>
                <strong>核对依据，留下判断</strong>
                <p>有用、冲突，或暂不确定</p>
              </div>
            </li>
            <li>
              <span><BookOpen :size="17" /></span>
              <div>
                <strong>由你确认，逐步验证</strong>
                <p>参考观点 → 假设 → 个人经验</p>
              </div>
            </li>
          </ol>
        </section>
        <section class="profile-tip">
          <span class="tip-icon"><Lightbulb :size="21" /></span>
          <h3>先让它了解一点你</h3>
          <p>已准备一份可编辑的示例画像。你可以先体验流程，再逐步换成自己的实际情况。</p>
          <RouterLink to="/profile" class="text-link"
            >查看我的画像<ArrowRight :size="15"
          /></RouterLink>
        </section>
        <div class="aside-footnote"><span class="online-dot" />默认规则模式 · 不发送资料到云端</div>
      </aside>
    </div>
  </div>
</template>
