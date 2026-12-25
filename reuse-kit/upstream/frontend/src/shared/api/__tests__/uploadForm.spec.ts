import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, uploadForm } from '../http'

/** 最小的 XMLHttpRequest 替身：记录请求，测试里手动触发进度和响应。 */
class FakeXhr {
  static last: FakeXhr
  method = ''
  url = ''
  headers: Record<string, string> = {}
  status = 0
  responseText = ''
  timeout = 0
  withCredentials = true
  upload: { onprogress: ((event: ProgressEvent) => void) | null } = { onprogress: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  ontimeout: (() => void) | null = null
  onabort: (() => void) | null = null
  sent: unknown
  aborted = false
  private responseHeaders: Record<string, string> = {}
  constructor() {
    FakeXhr.last = this
  }
  open(method: string, url: string) {
    this.method = method
    this.url = url
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }
  getResponseHeader(name: string) {
    return this.responseHeaders[name] ?? null
  }
  send(body: unknown) {
    this.sent = body
  }
  abort() {
    this.aborted = true
    this.onabort?.()
  }
  respond(status: number, body: unknown, headers: Record<string, string> = {}) {
    this.status = status
    this.responseText = typeof body === 'string' ? body : JSON.stringify(body)
    this.responseHeaders = headers
    this.onload?.()
  }
}

afterEach(() => vi.unstubAllGlobals())

describe('带进度的表单上传', () => {
  it('带令牌提交到 /api 路径，报告进度并解开信封', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)
    const ratios: number[] = []
    const form = new FormData()
    const pending = uploadForm<{ id: string }>('/x/report', form, {
      token: 't1',
      onProgress: (ratio) => ratios.push(ratio),
    })
    const xhr = FakeXhr.last
    expect(xhr.method).toBe('POST')
    expect(xhr.url).toBe('/api/x/report')
    expect(xhr.headers.Authorization).toBe('Bearer t1')
    expect(xhr.withCredentials).toBe(false)
    expect(xhr.sent).toBe(form)
    xhr.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 200 } as ProgressEvent)
    xhr.respond(200, { code: 0, message: 'OK', data: { id: 'r1' } })
    await expect(pending).resolves.toEqual({ id: 'r1' })
    expect(ratios).toEqual([0.25])
  })

  it('错误响应转成带中文 detail 的 ApiError', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)
    const pending = uploadForm('/x', new FormData(), { token: 't' })
    FakeXhr.last.respond(413, { detail: '视频不能超过 500 MB。' })
    const error = (await pending.catch((reason: unknown) => reason)) as ApiError
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(413)
    expect(error.detail).toBe('视频不能超过 500 MB。')
  })

  it('非 JSON 的代理错误页只保留状态码；取消上传会中止请求', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)
    const proxy = uploadForm('/x', new FormData(), { token: 't' })
    FakeXhr.last.respond(502, '<html>bad gateway</html>')
    await expect(proxy).rejects.toMatchObject({ status: 502, detail: undefined })

    const controller = new AbortController()
    const pending = uploadForm('/x', new FormData(), { token: 't', signal: controller.signal })
    controller.abort()
    expect(FakeXhr.last.aborted).toBe(true)
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })
})
