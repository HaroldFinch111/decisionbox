<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { HardDrive, ShieldCheck, Globe2, Download, Save, KeyRound, Info } from 'lucide-vue-next'
import { request, requestBlob } from '../shared/api/http'
import { changed, notify, report, saveBlob } from '../state'
import type { Settings } from '../types'
const settings = ref<Settings>(),
  key = ref(''),
  clearKey = ref(false),
  busy = ref(false),
  exporting = ref(false)
const failed = ref(false)
async function load() {
  try {
    settings.value = await request<Settings>('/settings')
    failed.value = false
  } catch (e) {
    failed.value = true
    report(e)
  }
}
onMounted(load)
async function save() {
  if (!settings.value) return
  busy.value = true
  try {
    const { mode, api_base, model } = settings.value
    settings.value = await request<Settings>('/settings', {
      method: 'PUT',
      body: { mode, api_base, model, api_key: key.value || null, clear_key: clearKey.value },
    })
    key.value = ''
    clearKey.value = false
    notify('设置已保存。')
    changed()
  } catch (e) {
    report(e)
  } finally {
    busy.value = false
  }
}
async function exportData() {
  exporting.value = true
  try {
    saveBlob(
      await requestBlob('/export'),
      '决策箱-' + new Date().toISOString().slice(0, 10) + '.json',
    )
    notify('记录已导出，不包含密钥和原始二进制文件。')
  } catch (e) {
    report(e)
  } finally {
    exporting.value = false
  }
}
</script>
<template>
  <div class="page settings-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">YOUR WORKSPACE, YOUR CONTROL</div>
        <h1>按你的方式运行。</h1>
        <p class="lead">选择处理方式，了解资料的去向。</p>
      </div>
    </div>
    <div v-if="failed && !settings" class="error-box">
      设置读取失败。<button class="text-link" @click="load">重新加载</button>
    </div>
    <div v-else-if="!settings" class="loading-box">正在读取设置…</div>
    <template v-else>
      <section class="panel">
        <div class="section-heading">
          <h2>提取方式</h2>
          <span class="tag">随时可切换</span>
        </div>
        <div class="mode-options">
          <label class="mode-option" :class="{ selected: settings.mode === 'local' }"
            ><input type="radio" v-model="settings.mode" value="local" /><HardDrive
              :size="22"
            /><strong>本地规则模式</strong>
            <p>无需密钥，按原文顺序取样并保留引用。用于测试审阅闭环，尚未验证提取质量。</p>
            <span class="tag">资料不出本机</span></label
          ><label class="mode-option" :class="{ selected: settings.mode === 'api' }"
            ><input type="radio" v-model="settings.mode" value="api" /><Globe2 :size="22" /><strong
              >兼容模型 API</strong
            >
            <p>将任务问题、画像和正文交给配置的服务。每次运行前，均由你确认发送范围。</p>
            <span class="tag">需要联网与自行配置</span></label
          >
        </div>
        <div class="api-fields">
          <label
            >API 基础地址<input
              v-model="settings.api_base"
              placeholder="https://api.openai.com/v1"
              maxlength="500"
              type="url"
            /><small
              >使用兼容 Chat Completions 的接口。地址以 /v1 等基础路径结尾，系统会追加
              /chat/completions。</small
            ></label
          >
          <div class="two-columns">
            <label
              >模型名称<input
                v-model="settings.model"
                placeholder="服务商提供的模型标识"
                maxlength="200" /></label
            ><label
              >API 密钥
              <div class="input-icon">
                <KeyRound :size="16" /><input
                  v-model="key"
                  type="password"
                  autocomplete="new-password"
                  :placeholder="settings.has_key ? '已有密钥，留空保留' : '尚未配置密钥'"
                  maxlength="500"
                /></div
            ></label>
          </div>
          <label v-if="settings.has_key" class="check-label"
            ><input type="checkbox" v-model="clearKey" />删除本机保存的密钥</label
          >
          <div class="notice subtle">
            <Info :size="18" />
            <p>
              API
              模式每次仅发起一次请求，无自动付费重试。兼容性与费用以服务商为准。取消可阻止结果写入，已发送的请求可能仍产生费用。
            </p>
          </div>
        </div>
        <div class="row end">
          <button class="button primary" :disabled="busy" @click="save">
            <Save :size="16" />{{ busy ? '保存中…' : '保存设置' }}
          </button>
        </div>
      </section>
      <section class="panel">
        <div class="section-heading">
          <h2><ShieldCheck :size="19" />数据与隐私</h2>
          <span class="tag">个人本机版</span>
        </div>
        <div class="data-row">
          <div>
            <h3>保存位置</h3>
            <p class="path-text">{{ settings.storage }}</p>
            <small class="muted"
              >SQLite 数据库、原文件和独立密钥文件保存在此目录。备份时请先关闭程序。</small
            >
          </div>
          <HardDrive :size="24" class="muted" />
        </div>
        <div class="data-row">
          <div>
            <h3>导出资料与审阅记录</h3>
            <p>导出 JSON 包含规范化正文、画像版本、判断和验证历史。</p>
            <small class="muted"
              >导出不含 API
              密钥、原始二进制文件。原文件可在任务内逐份下载，暂不支持一键导入恢复。</small
            >
          </div>
          <button class="button" :disabled="exporting" @click="exportData">
            <Download :size="16" />{{ exporting ? '导出中…' : '导出记录' }}
          </button>
        </div>
        <div class="notice warning">
          <p>
            首版没有账户系统和数据库静态加密，仅绑定本机地址。密钥单独保存在本机文本文件中，请保护
            Windows 账户和数据目录。Linux 环境使用同一份 Python 与前端代码，尚未进行实机验收。
          </p>
        </div>
      </section>
      <section class="panel licensing">
        <h2>参考实现与许可</h2>
        <p>
          部分 UI、时间格式与请求模块迁移自 fpga-tutor-web-v2，保留 YaomoHuanyue 的版权与完整 MIT +
          NO CLAUDE 许可。该许可包含额外使用限制。
        </p>
        <a href="/UPSTREAM-LICENSE.txt" target="_blank" rel="noopener" class="text-link"
          >查看上游完整许可证</a
        >
      </section>
    </template>
  </div>
</template>
