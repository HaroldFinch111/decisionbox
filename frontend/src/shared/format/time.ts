const DAY = 24 * 60 * 60 * 1000

const clock = new Intl.DateTimeFormat('zh-CN', {
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
})
const date = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric' })

function startOfDay(value: Date) {
  return new Date(value.getFullYear(), value.getMonth(), value.getDate()).getTime()
}

export interface DueLabel {
  text: string
  /** 24 小时内截止，需要提醒。 */
  urgent: boolean
  passed: boolean
}

/** 把截止时间说成人能直接理解的话；没有截止时间时如实说明。 */
export function dueLabel(dueAt: string | null | undefined, now = new Date()): DueLabel {
  if (!dueAt) return { text: '不限截止时间', urgent: false, passed: false }
  const due = new Date(dueAt)
  if (Number.isNaN(due.getTime())) return { text: '截止时间未知', urgent: false, passed: false }
  const diff = due.getTime() - now.getTime()
  if (diff <= 0) return { text: '已截止', urgent: false, passed: true }
  const days = Math.round((startOfDay(due) - startOfDay(now)) / DAY)
  const urgent = diff < DAY
  if (days === 0) return { text: `今天 ${clock.format(due)} 截止`, urgent, passed: false }
  if (days === 1) return { text: `明天 ${clock.format(due)} 截止`, urgent, passed: false }
  return { text: `${days} 天后截止（${date.format(due)}）`, urgent, passed: false }
}

/** 最近发生的时间，例如「3 分钟前」「昨天 14:20」。 */
export function relativeTime(value: string | null | undefined, now = new Date()): string {
  if (!value) return '时间未知'
  const time = new Date(value)
  if (Number.isNaN(time.getTime())) return '时间未知'
  const diff = now.getTime() - time.getTime()
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / 60000)} 分钟前`
  const days = Math.round((startOfDay(now) - startOfDay(time)) / DAY)
  if (days === 0) return `今天 ${clock.format(time)}`
  if (days === 1) return `昨天 ${clock.format(time)}`
  return `${date.format(time)} ${clock.format(time)}`
}

/** 按当前时刻问候。 */
export function greeting(now = new Date()): string {
  const hour = now.getHours()
  return hour < 6 ? '夜深了' : hour < 12 ? '早上好' : hour < 18 ? '下午好' : '晚上好'
}

const today = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })

/** 页头小标题中的日期，例如「10月26日星期一」。 */
export function todayLabel(now = new Date()): string {
  return today.format(now)
}
