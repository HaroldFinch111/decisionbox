<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { Plus, Save, Trash2, UserRound, History, X, RotateCcw } from 'lucide-vue-next'
import { request } from '../shared/api/http'
import { categories, notify, report, changed } from '../state'
import type { Profile } from '../types'
import { relativeTime } from '../shared/format/time'
const profile = ref<Profile>(),
  busy = ref(false),
  history = ref<Profile[]>([]),
  historyOpen = ref(false),
  error = ref(false),
  saved = ref('')
const dirty = computed(
  () => !!profile.value && JSON.stringify(profile.value.entries) !== saved.value,
)
const demo = computed(() => profile.value?.entries.some((e) => e.is_demo))
function beforeUnload(event: BeforeUnloadEvent) {
  if (dirty.value) event.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
onBeforeRouteLeave(() => !dirty.value || window.confirm('画像有未保存的修改，确定离开？'))
async function load() {
  try {
    profile.value = await request<Profile>('/profile')
    saved.value = JSON.stringify(profile.value.entries)
    error.value = false
  } catch (e) {
    error.value = true
    report(e)
  }
}
onMounted(load)
function add(category: string) {
  profile.value?.entries.push({
    id: crypto.randomUUID(),
    category,
    content: '',
    scope: '',
    is_demo: false,
  })
}
async function save() {
  if (!profile.value) return
  busy.value = true
  try {
    const entries = profile.value.entries.map(({ id, category, content, scope, is_demo }) => ({
      id,
      category,
      content,
      scope,
      is_demo,
    }))
    profile.value = await request<Profile>('/profile', {
      method: 'PUT',
      body: { expected_revision: profile.value.revision, entries },
    })
    saved.value = JSON.stringify(profile.value.entries)
    notify('画像新版本已保存，旧版本保留。')
    changed()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function showHistory() {
  try {
    history.value = await request<Profile[]>('/profile/history')
    historyOpen.value = true
  } catch (e) {
    report(e)
  }
}
</script>
<template>
  <div class="page narrow-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">A LITTLE CONTEXT, A BETTER QUESTION</div>
        <h1>理解你的处境。</h1>
        <p class="lead">记录当前的方法与开放问题，留出改变想法的空间。</p>
      </div>
      <div class="row">
        <button class="button" @click="showHistory"><History :size="16" />版本记录</button
        ><button
          class="button primary"
          :disabled="busy || !dirty || profile?.entries.some((e) => !e.content.trim())"
          @click="save"
        >
          <Save :size="16" />{{ busy ? '保存中…' : '保存画像' }}
        </button>
      </div>
    </div>
    <div v-if="demo" class="notice">
      <UserRound :size="19" />
      <div>
        <strong>这是一份虚构的基础示例画像</strong>
        <p>
          它用于完成学习方法场景的开发验证。请按实际情况编辑，并在逐条核实后取消“示例”标记。画像质量将在后续验证阶段完善。
        </p>
      </div>
    </div>
    <div v-if="error" class="error-box">
      读取失败。<button class="text-link" @click="load">重新加载</button>
    </div>
    <div v-else-if="!profile" class="loading-box">正在读取画像…</div>
    <template v-else
      ><div class="row spaced profile-meta">
        <span class="muted"
          >当前版本 v{{ profile.revision }} · {{ profile.entries.length }} 个条目 ·
          {{ relativeTime(profile.created_at) }}</span
        ><span v-if="dirty" class="unsaved">有未保存的修改</span>
      </div>
      <div class="profile-grid">
        <section v-for="(label, key) in categories" :key="key" class="profile-section">
          <div class="section-heading">
            <h2>{{ label }}</h2>
            <button
              class="icon-button"
              :aria-label="'添加' + label"
              :disabled="profile.entries.length >= 60"
              @click="add(String(key))"
            >
              <Plus :size="18" />
            </button>
          </div>
          <p v-if="!profile.entries.some((e) => e.category === key)" class="empty-caption">
            {{ key === 'verified' ? '这里留给你亲自实践后的经验。' : '还没有条目，可以随时补充。' }}
          </p>
          <div
            v-for="entry in profile.entries.filter((e) => e.category === key)"
            :key="entry.id"
            class="profile-entry"
          >
            <label class="sr-only" :for="entry.id">{{ label }}内容</label
            ><textarea
              :id="entry.id"
              v-model="entry.content"
              rows="3"
              maxlength="2000"
              placeholder="写下你的实际情况或判断…"
            /><label class="scope-label"
              >适用范围<input
                v-model="entry.scope"
                maxlength="500"
                placeholder="适用条件或暂定范围"
            /></label>
            <div class="row spaced">
              <label class="check-label"
                ><input type="checkbox" v-model="entry.is_demo" />示例条目</label
              ><button
                class="icon-button danger-text"
                aria-label="删除画像条目"
                @click="profile.entries.splice(profile.entries.indexOf(entry), 1)"
              >
                <Trash2 :size="15" />
              </button>
            </div>
            <small class="muted">{{
              entry.is_demo
                ? '来源为系统虚构示例，未经本人确认'
                : entry.source || '保存后标记为用户手动确认'
            }}</small>
          </div>
        </section>
      </div>
      <div class="notice subtle">
        <span
          >画像不会因提取或保存经验而自动改变。每次保存都会生成新版本，既往任务保留提取时的画像快照。</span
        ><button class="text-link" :disabled="!dirty" @click="load">
          <RotateCcw :size="15" />撤销未保存修改
        </button>
      </div></template
    >
    <div v-if="historyOpen" class="drawer-backdrop" @click.self="historyOpen = false">
      <aside class="drawer">
        <div class="section-heading">
          <h2>画像版本记录</h2>
          <button class="icon-button" aria-label="关闭版本记录" @click="historyOpen = false">
            <X :size="20" />
          </button>
        </div>
        <section v-for="version in history" :key="version.revision" class="history-version">
          <h3>
            v{{ version.revision }} <small>{{ relativeTime(version.created_at) }}</small>
          </h3>
          <div v-for="e in version.entries" :key="e.id" class="history-profile-entry">
            <span class="tag">{{ categories[e.category] }}</span>
            <p>{{ e.content }}</p>
          </div>
        </section>
      </aside>
    </div>
  </div>
</template>
