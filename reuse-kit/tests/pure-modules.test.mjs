// 针对实际提取的上游纯函数执行离线冒烟测试，不触发外部服务或安装依赖。
import assert from 'node:assert/strict'
import test from 'node:test'
import { safeHttpsUrl } from '../upstream/frontend/src/shared/url.ts'
import {
  extensionOf,
  toneOf,
  badgeOf,
  sizeText,
  previewable,
} from '../upstream/frontend/src/shared/files/fileKinds.ts'
import {
  dueLabel,
  relativeTime,
  greeting,
} from '../upstream/frontend/src/shared/format/time.ts'

test('HTTPS 来源可正常显示', () => {
  assert.equal(safeHttpsUrl('https://example.com/source'), 'https://example.com/source')
})
test('拒绝脚本和 data 协议', () => {
  assert.equal(safeHttpsUrl('javascript:alert(1)'), null)
  assert.equal(safeHttpsUrl('data:text/html,test'), null)
})
test('非 HTTPS、缺失或无效来源返回空值', () => {
  for (const value of ['http://example.com', '', null, undefined, 'invalid']) {
    assert.equal(safeHttpsUrl(value), null)
  }
})
test('Windows 路径和大写扩展名可识别', () => {
  assert.equal(extensionOf('C:\\资料\\方法.PDF'), 'pdf')
  assert.equal(toneOf('C:\\资料\\方法.PDF'), 'pdf')
})
test('Word 和 PDF 使用文档类型标签', () => {
  assert.equal(badgeOf('学习方法.docx'), 'DOC')
  assert.equal(badgeOf('学习方法.pdf'), 'PDF')
})
test('无扩展名文本与隐藏文件分别处理', () => {
  assert.equal(toneOf('README'), 'text')
  assert.equal(extensionOf('.env'), '')
})
test('未知扩展名不误认为支持的文本', () => {
  assert.equal(toneOf('资料.unknown'), 'other')
  assert.equal(previewable('资料.unknown'), false)
})
test('文本支持行级预览而 PDF 使用独立预览器', () => {
  assert.equal(previewable('资料.md'), true)
  assert.equal(previewable('资料.pdf'), false)
})
test('文件大小支持边界值', () => {
  assert.equal(sizeText(0), '0 B')
  assert.equal(sizeText(1024), '1 KB')
  assert.equal(sizeText(1024 * 1024), '1 MB')
})
test('无效大小返回空提示', () => {
  for (const value of [-1, NaN, null, undefined]) assert.equal(sizeText(value), '')
})
test('缺失或无效日期不会显示错误时间', () => {
  assert.equal(dueLabel(null).text, '不限截止时间')
  assert.equal(dueLabel('invalid').text, '截止时间未知')
  assert.equal(relativeTime('invalid'), '时间未知')
})
test('时间显示使用传入时刻进行稳定验证', () => {
  const now = new Date(2026, 11, 25, 10, 0, 0)
  assert.equal(relativeTime(new Date(now.getTime() - 180000).toISOString(), now), '3 分钟前')
  assert.equal(dueLabel(new Date(now.getTime() - 1).toISOString(), now).passed, true)
  assert.equal(greeting(now), '早上好')
})
