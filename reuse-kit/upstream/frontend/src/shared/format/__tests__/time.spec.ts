import { describe, expect, it } from 'vitest'
import { dueLabel, greeting, relativeTime, todayLabel } from '../time'

const now = new Date(2026, 9, 26, 10, 0)
const at = (day: number, hour: number, minute = 0) =>
  new Date(2026, 9, day, hour, minute).toISOString()

describe('dueLabel', () => {
  it('explains missing and invalid deadlines', () => {
    expect(dueLabel(null, now).text).toBe('不限截止时间')
    expect(dueLabel('not-a-date', now).text).toBe('截止时间未知')
  })

  it('marks passed, same-day, next-day, and later deadlines', () => {
    expect(dueLabel(at(26, 9), now)).toMatchObject({ text: '已截止', passed: true })
    expect(dueLabel(at(26, 18), now)).toMatchObject({ text: '今天 18:00 截止', urgent: true })
    expect(dueLabel(at(27, 8), now)).toMatchObject({ text: '明天 08:00 截止', urgent: true })
    expect(dueLabel(at(27, 12), now)).toMatchObject({ text: '明天 12:00 截止', urgent: false })
    expect(dueLabel(at(29, 12), now).text).toBe('3 天后截止（10月29日）')
  })
})

describe('relativeTime', () => {
  it('uses short phrases for recent events', () => {
    expect(relativeTime(at(26, 9, 59), now)).toBe('1 分钟前')
    expect(relativeTime(at(26, 7, 5), now)).toBe('今天 07:05')
    expect(relativeTime(at(25, 14, 20), now)).toBe('昨天 14:20')
    expect(relativeTime(at(20, 9), now)).toBe('10月20日 09:00')
    expect(relativeTime(null, now)).toBe('时间未知')
  })
})

describe('greeting and date', () => {
  it('greets by the hour and names the day', () => {
    expect(greeting(new Date(2026, 9, 26, 3))).toBe('夜深了')
    expect(greeting(new Date(2026, 9, 26, 9))).toBe('早上好')
    expect(greeting(new Date(2026, 9, 26, 15))).toBe('下午好')
    expect(greeting(new Date(2026, 9, 26, 21))).toBe('晚上好')
    expect(todayLabel(new Date(2026, 9, 26, 9))).toBe('10月26日星期一')
  })
})
