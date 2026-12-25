<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BookOpen,
  Search,
  ArrowUpRight,
  ArrowLeft,
  Plus,
  PencilLine,
  Trash2,
  FlaskConical,
  ExternalLink,
  X,
  Quote,
  CheckCircle2,
  HelpCircle,
} from 'lucide-vue-next'
import { request } from '../shared/api/http'
import { changed, notify, report, statuses, judgmentLabel } from '../state'
import { relativeTime } from '../shared/format/time'
import type { Document, Experience, Validation } from '../types'
import ConfirmDialog from '../shared/ui/ConfirmDialog.vue'
import EmptyState from '../shared/ui/EmptyState.vue'
const route = useRoute(),
  router = useRouter(),
  id = route.params.id ? String(route.params.id) : ''
const list = ref<Experience[]>([]),
  item = ref<Experience>(),
  loading = ref(true),
  error = ref(false),
  search = ref(''),
  filter = ref('all'),
  busy = ref(false),
  validationOpen = ref(false),
  editOpen = ref(false),
  deleteOpen = ref(false),
  source = ref<Document>()
const validation = ref({
  context: '',
  action: '',
  observation: '',
  conclusion: 'uncertain',
  limitations: '',
})
const edit = ref({
  title: '',
  content: '',
  conditions: '',
  status: 'hypothesis',
  verified_ack: false,
})
const filtered = computed(() =>
  list.value
    .filter((e) => (e.title + e.content).includes(search.value))
    .filter((e) => filter.value === 'all' || e.status === filter.value),
)
async function load() {
  try {
    if (id) item.value = await request<Experience>('/experiences/' + id)
    else list.value = await request<Experience[]>('/experiences')
    error.value = false
  } catch (e) {
    error.value = true
    report(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)
async function saveValidation() {
  busy.value = true
  try {
    await request('/experiences/' + id + '/validations', { body: validation.value })
    validationOpen.value = false
    validation.value = {
      context: '',
      action: '',
      observation: '',
      conclusion: 'uncertain',
      limitations: '',
    }
    await load()
    notify('实践记录已保存，经验状态由你另行确认。')
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
function openEdit() {
  if (!item.value) return
  edit.value = {
    title: item.value.title,
    content: item.value.content,
    conditions: item.value.conditions,
    status: item.value.status,
    verified_ack: false,
  }
  editOpen.value = true
}
async function saveEdit() {
  if (!item.value) return
  busy.value = true
  try {
    await request('/experiences/' + id, {
      method: 'PUT',
      body: { ...edit.value, expected_revision: item.value.revision },
    })
    editOpen.value = false
    await load()
    notify('经验已更新，旧版本保留。')
    changed()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function remove() {
  busy.value = true
  try {
    await request('/experiences/' + id, { method: 'DELETE' })
    notify('经验和实践记录已删除，原任务记录保留。')
    changed()
    router.push('/experiences')
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function viewSource(docId: string) {
  try {
    source.value = await request<Document>('/documents/' + docId)
  } catch (e) {
    report(e)
    notify('原资料可能已随任务删除，以下摘录快照仍然保留。', true)
  }
}
const conclusions: Record<string, string> = {
  helpful: '有帮助',
  unhelpful: '没有帮助',
  uncertain: '尚不确定',
}
</script>
<template>
  <div class="page experiences-page">
    <template v-if="!id"
      ><div class="page-heading">
        <div>
          <div class="eyebrow">COLLECT THOUGHTFULLY, VERIFY GRADUALLY</div>
          <h1>慢慢形成自己的方法。</h1>
          <p class="lead">把值得留下的观点，变成有条件、有来处的个人经验。</p>
        </div>
        <RouterLink to="/tasks" class="button"><Plus :size="16" />从审阅任务中添加</RouterLink>
      </div>
      <div class="filter-bar">
        <div class="tabs">
          <button :class="{ active: filter === 'all' }" @click="filter = 'all'">
            全部<span>{{ list.length }}</span></button
          ><button
            v-for="(s, k) in statuses"
            :key="k"
            :class="{ active: filter === k }"
            @click="filter = String(k)"
          >
            {{ s }}
          </button>
        </div>
        <div class="search-field">
          <Search :size="16" /><input
            v-model="search"
            aria-label="搜索经验"
            placeholder="搜索经验"
          />
        </div></div></template
    ><RouterLink v-else to="/experiences" class="back-link"
      ><ArrowLeft :size="15" />个人经验</RouterLink
    >
    <div v-if="loading" class="loading-box">正在读取经验…</div>
    <div v-else-if="error" class="error-box">
      经验读取失败或已删除。<button class="text-link" @click="load">重新加载</button>
    </div>
    <template v-else-if="!id"
      ><EmptyState
        v-if="!filtered.length"
        :icon="BookOpen"
        :title="list.length ? '没有找到匹配的经验' : '这里留给真正值得留下的内容'"
        description="在任务里完成候选审阅和方法对照，由你明确确认后，内容才会出现在这里。"
        ><RouterLink to="/tasks" class="button primary"
          >去审阅资料<ArrowUpRight :size="15" /></RouterLink
      ></EmptyState>
      <div v-else class="experience-grid">
        <RouterLink
          v-for="e in filtered"
          :key="e.id"
          :to="'/experiences/' + e.id"
          class="experience-card"
          ><div class="row spaced">
            <span class="tag" :class="e.status">{{ statuses[e.status] }}</span><ArrowUpRight
              :size="18"
              class="muted"
            />
          </div>
          <h2>{{ e.title }}</h2>
          <p>{{ e.content }}</p>
          <div class="experience-card-footer">
            <span><Quote :size="13" />{{ e.candidates.length }} 条依据</span
            ><time>{{ relativeTime(e.confirmed_at) }}</time>
          </div></RouterLink
        >
      </div></template
    >
    <template v-else-if="item"
      ><div class="page-heading">
        <div>
          <div class="row">
            <span class="tag" :class="item.status">{{ statuses[item.status] }}</span><span
              class="muted small-text"
              >v{{ item.revision }} · {{ relativeTime(item.confirmed_at) }}由你确认</span
            >
          </div>
          <h1>{{ item.title }}</h1>
        </div>
        <div class="row">
          <button class="button" @click="openEdit"><PencilLine :size="15" />修改经验</button
          ><button class="icon-button danger-text" aria-label="删除经验" @click="deleteOpen = true">
            <Trash2 :size="17" />
          </button>
        </div>
      </div>
      <div class="experience-detail-grid">
        <div>
          <section class="panel experience-body">
            <span class="field-kicker">我的理解与方法</span>
            <p class="experience-content pre-wrap">{{ item.content }}</p>
            <div v-if="item.conditions" class="condition-block">
              <span class="field-kicker">适用条件与限制</span>
              <p class="pre-wrap">{{ item.conditions }}</p>
            </div>
            <div class="row spaced">
              <span class="muted small-text"
                >源自画像 v{{ item.profile_revision }} 的审阅上下文</span
              ><RouterLink :to="'/tasks/' + item.task_id" class="text-link"
                >回到原任务<ExternalLink :size="13"
              /></RouterLink>
            </div>
          </section>
          <section class="panel">
            <div class="section-heading">
              <h2>保留的原文依据</h2>
              <span class="count">{{ item.candidates.length }}</span>
            </div>
            <div v-for="c in item.candidates" :key="c.id" class="experience-evidence">
              <div class="row spaced">
                <span class="tag">{{ judgmentLabel(c.judgment?.status) }}</span><span
                  class="small-text muted"
                  >{{ c.mode === 'local' ? '规则取样' : '模型候选' }}</span
                >
              </div>
              <h3>{{ c.claim }}</h3>
              <blockquote>
                <p>{{ c.evidence.quote }}</p>
              </blockquote>
              <button class="source-link" @click="viewSource(c.evidence.document_id)">
                {{ c.evidence.document_title }} · 第 {{ c.evidence.ordinal }} 段<ExternalLink
                  :size="12"
                />
              </button>
              <p v-if="c.judgment?.reason" class="small-text muted">
                当时的判断原因 · {{ c.judgment.reason }}
              </p>
              <p v-if="c.judgment?.correction" class="small-text">
                我的纠正 · {{ c.judgment.correction }}
              </p>
            </div>
            <p class="small-text muted">
              摘录与当时的判断作为快照保留。原任务删除后，完整原文不再可用。
            </p>
          </section>
          <section v-if="item.history.length" class="panel">
            <h2>经验修改记录</h2>
            <details v-for="v in item.history" :key="v.revision" class="experience-revision">
              <summary>
                v{{ v.revision }} · {{ statuses[v.status] }} · {{ relativeTime(v.changed_at) }}
              </summary>
              <h3>{{ v.title }}</h3>
              <p class="pre-wrap">{{ v.content }}</p>
              <p>{{ v.conditions }}</p>
            </details>
          </section>
        </div>
        <aside>
          <section class="panel validation-panel">
            <div class="section-heading">
              <h2><FlaskConical :size="19" />在实践中验证</h2>
              <span class="count">{{ item.validations.length }}</span>
            </div>
            <p class="small-text muted">记录具体情境、采取的行动和观察。相反的结果同样值得留下。</p>
            <button class="button primary full-width" @click="validationOpen = true">
              <Plus :size="16" />添加实践记录
            </button>
            <div v-if="!item.validations.length" class="validation-empty">
              <HelpCircle :size="25" />
              <p>还没有实践记录。<br />可以先从一次小尝试开始。</p>
            </div>
            <article v-for="v in item.validations" :key="v.id" class="validation-entry">
              <div class="row spaced">
                <span class="tag" :class="v.conclusion">{{
                  conclusions[v.conclusion]
                }}</span><time>{{ relativeTime(v.created_at) }}</time>
              </div>
              <dl>
                <dt>实践情境</dt>
                <dd>{{ v.context }}</dd>
                <dt>采取行动</dt>
                <dd>{{ v.action }}</dd>
                <dt>观察结果</dt>
                <dd>{{ v.observation }}</dd>
                <template v-if="v.limitations"
                  ><dt>限制与反例</dt>
                  <dd>{{ v.limitations }}</dd></template
                >
              </dl>
            </article>
            <p class="small-text muted">
              添加记录不会自动升级经验状态。你可以通过“修改经验”明确确认状态。
            </p>
          </section>
        </aside>
      </div></template
    >
    <ConfirmDialog
      :open="validationOpen"
      title="记录一次真实的尝试"
      confirm-text="保存实践记录"
      :busy="busy"
      :disabled="
        !validation.context.trim() || !validation.action.trim() || !validation.observation.trim()
      "
      wide
      @cancel="validationOpen = false"
      @confirm="saveValidation"
      ><label
        >实践情境<textarea
          v-model="validation.context"
          maxlength="2000"
          rows="2"
          placeholder="什么时间、主题和条件下进行了尝试？"
        /></label
      ><label
        >采取的行动<textarea
          v-model="validation.action"
          maxlength="3000"
          rows="2"
          placeholder="你实际做了什么？"
        /></label
      ><label
        >观察到的结果<textarea
          v-model="validation.observation"
          maxlength="3000"
          rows="3"
          placeholder="记录具体表现，保留不符合预期的观察"
        /></label
      ><label
        >这次的判断<select v-model="validation.conclusion">
          <option v-for="(s, k) in conclusions" :key="k" :value="k">{{ s }}</option>
        </select></label
      ><label
        >限制与反例 <span class="muted">可选</span
        ><textarea v-model="validation.limitations" maxlength="2000" rows="2" /></label
    ></ConfirmDialog>
    <ConfirmDialog
      :open="editOpen"
      title="修订这条个人经验"
      confirm-text="确认修改"
      :busy="busy"
      :disabled="
        !edit.title.trim() ||
        !edit.content.trim() ||
        (edit.status === 'verified' && !edit.verified_ack)
      "
      wide
      @cancel="editOpen = false"
      @confirm="saveEdit"
      ><label>标题<input v-model="edit.title" maxlength="160" /></label
      ><label>内容<textarea v-model="edit.content" rows="5" maxlength="5000" /></label
      ><label>适用条件<textarea v-model="edit.conditions" rows="2" maxlength="2000" /></label
      ><label
        >状态<select v-model="edit.status">
          <option v-for="(s, k) in statuses" :key="k" :value="k">{{ s }}</option>
        </select></label
      ><label v-if="edit.status === 'verified'" class="check-label consent-check"
        ><input
          type="checkbox"
          v-model="edit.verified_ack"
        />我已经亲自实践，并确认在所述条件下成立</label
      >
      <p class="small-text muted">旧版本会保留，画像不会自动更改。</p></ConfirmDialog
    >
    <ConfirmDialog
      :open="deleteOpen"
      title="删除这条经验？"
      confirm-text="删除经验和实践记录"
      :busy="busy"
      danger
      @cancel="deleteOpen = false"
      @confirm="remove"
      ><p>经验及其实践记录将被删除，无法在界面撤销。原任务中的资料与判断保留。</p></ConfirmDialog
    >
    <div v-if="source" class="drawer-backdrop" @click.self="source = undefined">
      <aside class="drawer source-drawer">
        <div class="section-heading">
          <h2>{{ source.title }}</h2>
          <button class="icon-button" aria-label="关闭原文" @click="source = undefined">
            <X :size="20" />
          </button>
        </div>
        <p v-if="source.source" class="source-note">{{ source.source }}</p>
        <div v-for="s in source.segments" :key="s.id" class="source-segment">
          <span class="segment-label"
            >{{ s.page ? '第 ' + s.page + ' 页 · ' : '' }}段落 {{ s.ordinal }}</span
          >
          <p>{{ s.text }}</p>
        </div>
      </aside>
    </div>
  </div>
</template>
