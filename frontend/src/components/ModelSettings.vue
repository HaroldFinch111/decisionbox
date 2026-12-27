<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Download, KeyRound, Server, ShieldCheck, Check, Sun, Moon } from 'lucide-vue-next'
import ModalFrame from './ModalFrame.vue'
import { request, requestBlob, apiMessage } from '../shared/api/http'
import type { Settings } from '../agent-types'
import { appearance, appearancePersisted, setAppearance } from '../appearance'
const emit = defineEmits<{ close: []; saved: [] }>()
const settings = ref<Settings>()
const apiKey = ref('')
const clearKey = ref(false)
const error = ref('')
const success = ref('')
const saving = ref(false)
const archive = ref(0)
onMounted(async () => {
  try {
    settings.value = await request<Settings>('/settings')
    archive.value = (await request<{ task_count: number }>('/v3/archive')).task_count
  } catch (e) {
    error.value = apiMessage(e, '无法读取设置。')
  }
})
function useDeepSeek() {
  if (settings.value) {
    settings.value.api_base = 'https://api.deepseek.com'
    settings.value.model = 'deepseek-chat'
    settings.value.mode = 'api'
  }
}
async function save() {
  if (!settings.value) return
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    const s = settings.value
    settings.value = await request<Settings>('/settings', {
      method: 'PUT',
      body: {
        mode: s.mode,
        api_base: s.api_base.trim(),
        model: s.model.trim(),
        api_key: apiKey.value || null,
        clear_key: clearKey.value,
      },
    })
    apiKey.value = ''
    clearKey.value = false
    success.value = '模型设置已保存。'
    emit('saved')
  } catch (e) {
    error.value = apiMessage(e, '设置保存失败。')
  } finally {
    saving.value = false
  }
}
async function download() {
  try {
    const blob = await requestBlob('/v3/export')
    const link = document.createElement('a')
    const url = URL.createObjectURL(blob)
    link.href = url
    link.download = 'decisionbox-v3-export.json'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e) {
    error.value = apiMessage(e, '导出失败。')
  }
}
</script>
<template>
  <ModalFrame title="设置与隐私" @close="emit('close')">
    <p v-if="error" class="notice" role="alert">{{ error }}</p>
    <p v-if="success" class="notice" role="status"><Check :size="16" />{{ success }}</p>
    <section class="appearance-settings" aria-labelledby="appearance-heading">
      <h3 id="appearance-heading">外观</h3>
      <p id="appearance-help" class="small muted">默认浅色，由你手动切换，不跟随系统外观。</p>
      <fieldset class="appearance-options" aria-describedby="appearance-help">
        <legend class="visually-hidden">选择外观</legend>
        <label :class="['appearance-option', { selected: appearance === 'light' }]">
          <input
            type="radio"
            name="appearance"
            value="light"
            :checked="appearance === 'light'"
            @change="setAppearance('light')"
          />
          <Sun :size="18" aria-hidden="true" /><span>浅色</span>
        </label>
        <label :class="['appearance-option', { selected: appearance === 'dark' }]">
          <input
            type="radio"
            name="appearance"
            value="dark"
            :checked="appearance === 'dark'"
            @change="setAppearance('dark')"
          />
          <Moon :size="18" aria-hidden="true" /><span>深色</span>
        </label>
      </fieldset>
      <p v-if="appearancePersisted" class="small muted">选择立即生效，并保存在当前浏览器。</p>
      <p v-else class="small notice" role="status">
        浏览器限制了本机存储，本次选择仅在当前页面生效。
      </p>
    </section>
    <form v-if="settings" class="settings-form" @submit.prevent="save">
      <section>
        <h3><Server :size="18" />共享模型服务</h3>
        <p class="muted small">三个领域共用服务配置，各自的对话和知识独立发送。</p>
        <label
          >运行方式<select v-model="settings.mode">
            <option value="api">使用模型 API</option>
            <option value="local">暂停模型调用，仅本机整理资料</option>
          </select></label
        >
        <div class="field-heading">
          <span class="small">服务配置</span
          ><button type="button" class="text-button" @click="useDeepSeek">
            填入 DeepSeek 官方地址
          </button>
        </div>
        <label
          >API 基础地址<input
            v-model="settings.api_base"
            type="url"
            required
            placeholder="https://api.deepseek.com"
        /></label>
        <label
          >模型名称<input
            v-model="settings.model"
            placeholder="deepseek-chat"
            :required="settings.mode === 'api'"
        /></label>
        <label
          ><span><KeyRound :size="15" /> API 密钥</span
          ><input
            v-model="apiKey"
            type="password"
            autocomplete="new-password"
            :placeholder="settings.has_key ? '已保存密钥，留空保持不变' : '输入你的 API 密钥'"
        /></label>
        <label v-if="settings.has_key" class="check-label"
          ><input v-model="clearKey" type="checkbox" />清除已保存的密钥</label
        >
        <p class="muted small">
          保存后，发送消息即调用所配置的服务，可能产生供应商费用。此操作只保存配置，不发送付费测试请求。
        </p>
        <button class="button primary" :disabled="saving">
          {{ saving ? '正在保存…' : '保存模型设置' }}
        </button>
      </section>
      <section>
        <h3><ShieldCheck :size="18" />数据如何使用</h3>
        <p>
          模型会收到当前对话、资料片段，以及当前领域所需的个人知识和提取规则。其他领域的数据不会加入请求。
        </p>
        <p>
          对话、原始文件和知识保存在本机。密钥由后端单独保存，界面及普通导出均不返回密钥。本机数据目前未加密，云端数据保留政策由供应商决定。
        </p>
        <p class="small muted">
          不会自动读取网页、搜索或抓取链接。文本来自你手动提供的资料。AI
          可能出现误解，请核对原文与时效。
        </p>
      </section>
      <section>
        <h3><Download :size="18" />本机数据</h3>
        <p class="small muted storage-path">{{ settings.storage }}</p>
        <p class="small muted">
          知识移除后保留版本记录。旧版
          {{ archive }}
          个任务已独立归档，没有导入三个领域。完整导出包含全部领域、旧版记录及规范化原文，不含密钥和原始二进制文件。
        </p>
        <button type="button" class="button" @click="download">
          <Download :size="16" />导出全部记录
        </button>
      </section>
      <p class="small muted">
        决策箱 v0.3 · 本机单用户应用 ·
        <a href="/UPSTREAM-LICENSE.txt" target="_blank" rel="noopener">上游许可证</a>
      </p>
    </form>
    <p v-else-if="!error" role="status">正在读取本机设置…</p>
  </ModalFrame>
</template>
