<script setup lang="ts">
import { ref, watch } from 'vue'
import { Quote, ExternalLink, ChevronDown, Check, PencilLine } from 'lucide-vue-next'
import { request } from '../shared/api/http'
import { judgments, notify, report } from '../state'
import type { Candidate, Judgment } from '../types'
const props = defineProps<{ candidate: Candidate; index: number; selected: boolean }>()
const emit = defineEmits<{
  select: [id: string]
  source: [candidate: Candidate]
  updated: [candidate: Candidate]
}>()
const draft = ref<Judgment>({
    status: null,
    reason: '',
    correction: '',
    feedback_use_consent: false,
  }),
  busy = ref(false),
  expanded = ref(false)
watch(
  () => props.candidate,
  (c) =>
    (draft.value = {
      status: c.judgment?.status || null,
      reason: c.judgment?.reason || '',
      correction: c.judgment?.correction || '',
      feedback_use_consent: c.judgment?.feedback_use_consent || false,
    }),
  { immediate: true },
)
async function save(status = draft.value.status) {
  busy.value = true
  try {
    const updated = await request<Candidate>('/candidates/' + props.candidate.id + '/judgment', {
      method: 'PUT',
      body: { ...draft.value, status, expected_revision: props.candidate.revision },
    })
    emit('updated', updated)
    notify(status ? '判断已保存。' : '已撤销判断，历史记录保留。')
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
const relations: Record<string, string> = {
  supplement: '可能补充',
  duplicate: '可能重复',
  conflict: '可能冲突',
  outside: '关系待判断',
}
</script>
<template>
  <article
    class="candidate-card"
    :class="{ 'is-selected': selected, 'is-reviewed': candidate.judgment?.status }"
  >
    <div class="candidate-heading">
      <label class="candidate-select"
        ><input
          type="checkbox"
          :checked="selected"
          @change="emit('select', candidate.id)"
          :aria-label="'选择候选 ' + index"
        /><span class="candidate-number">{{ String(index).padStart(2, '0') }}</span></label
      ><span class="tag">{{ relations[candidate.relation] }}</span
      ><span class="candidate-mode"
        >{{ candidate.mode === 'local' ? '规则取样' : '模型候选' }} · 画像 v{{
          candidate.profile_revision
        }}</span
      >
    </div>
    <h3>{{ candidate.claim }}</h3>
    <p v-if="candidate.paraphrase !== candidate.claim" class="candidate-paraphrase">
      {{ candidate.mode === 'local' ? '规则转述' : '模型转述' }} · {{ candidate.paraphrase }}
    </p>
    <blockquote>
      <Quote :size="15" />
      <div>
        <p>{{ candidate.evidence.quote }}</p>
        <button class="source-link" @click="emit('source', candidate)">
          {{ candidate.evidence.document_title }} ·
          {{ candidate.evidence.page ? '第 ' + candidate.evidence.page + ' 页 · ' : '' }}第
          {{ candidate.evidence.ordinal }} 段<ExternalLink :size="12" />
        </button>
      </div>
    </blockquote>
    <div class="candidate-detail">
      <span class="field-kicker">与当前问题的关联</span>
      <p>{{ candidate.relevance }}</p>
    </div>
    <div class="candidate-condition">
      <span>适用条件</span>
      <p>{{ candidate.conditions }}</p>
    </div>
    <details class="candidate-more">
      <summary>局限与不确定性<ChevronDown :size="14" /></summary>
      <p>{{ candidate.limitations }}</p>
      <p>{{ candidate.uncertainty }}</p>
    </details>
    <div class="judgment-area">
      <div class="row spaced">
        <span class="field-kicker">你的判断</span
        ><button
          v-if="candidate.judgment?.status"
          class="text-link muted"
          :disabled="busy"
          @click="save(null)"
        >
          撤销判断
        </button>
      </div>
      <div class="judgment-options">
        <button
          v-for="j in judgments"
          :key="j.value"
          :class="[j.value, { active: draft.status === j.value }]"
          :aria-pressed="draft.status === j.value"
          :disabled="busy"
          @click="save(j.value)"
        >
          <Check v-if="draft.status === j.value" :size="12" />{{ j.label }}
        </button>
      </div>
      <button class="text-link feedback-toggle" @click="expanded = !expanded">
        <PencilLine :size="14" />{{ expanded ? '收起补充' : '补充原因或纠正转述'
        }}<span
          v-if="candidate.judgment?.reason || candidate.judgment?.correction"
          class="small-dot"
        />
      </button>
      <div v-if="expanded" class="feedback-form">
        <label
          >判断原因<textarea
            v-model="draft.reason"
            rows="2"
            maxlength="2000"
            placeholder="为什么适合或不适合你？哪些条件需要补充？"
          /></label
        ><label
          >你的纠正或改写<textarea
            v-model="draft.correction"
            rows="2"
            maxlength="3000"
            placeholder="如果转述有误，在这里写下你的理解"
          /></label
        ><label class="check-label"
          ><input
            type="checkbox"
            v-model="draft.feedback_use_consent"
          />允许将这条反馈用于本任务的后续提取</label
        ><small class="muted">API 模式下，允许使用的反馈会进入下一次发送范围，届时仍需确认。</small>
        <div class="row end">
          <button class="button small" :disabled="busy" @click="save()">
            {{ busy ? '保存中…' : '保存补充' }}
          </button>
        </div>
      </div>
    </div>
  </article>
</template>
