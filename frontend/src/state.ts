import { reactive } from 'vue'
import { apiMessage } from './shared/api/http'
export const ui = reactive({ toast: '', error: false, version: 0 })
let timer: ReturnType<typeof setTimeout>
export function notify(message: string, error = false) {
  ui.toast = message
  ui.error = error
  clearTimeout(timer)
  timer = setTimeout(() => (ui.toast = ''), 6500)
}
export function report(error: unknown) {
  notify(apiMessage(error, '操作未完成，请重试。'), true)
}
export function changed() {
  ui.version++
}
export const judgments = [
  { value: 'useful', label: '有用', tone: 'success' },
  { value: 'conditional', label: '条件性有用', tone: 'warning' },
  { value: 'conflict', label: '存在冲突', tone: 'danger' },
  { value: 'irrelevant', label: '无关', tone: 'neutral' },
  { value: 'insufficient', label: '依据不足', tone: 'warning' },
  { value: 'uncertain', label: '暂不确定', tone: 'neutral' },
]
export const statuses: Record<string, string> = {
  reference: '参考观点',
  hypothesis: '待验证假设',
  verified: '已验证经验',
}
export const categories: Record<string, string> = {
  situation: '当前情况',
  method: '现行方法',
  judgment: '已有判断',
  verified: '已验证经验',
  hypothesis: '待验证假设',
  question: '开放问题',
}
export function judgmentLabel(value: string | null | undefined) {
  return judgments.find((j) => j.value === value)?.label || '待审阅'
}
export function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}
