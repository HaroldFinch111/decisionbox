import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiMessage, loginError, request } from '../http'

function respond(body: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })),
  )
}

afterEach(() => vi.unstubAllGlobals())

describe('request envelopes', () => {
  it('unwraps the standard envelope', async () => {
    respond({ code: 0, message: 'ok', data: { value: 1 } })
    await expect(request('/x')).resolves.toEqual({ value: 1 })
  })

  it('treats a success envelope without data as success with no content', async () => {
    // 后端删除、标记已读等成功时只返回 { code: 0, message }，不能当成失败。
    respond({ code: 0, message: 'OK' })
    await expect(request('/x', { method: 'DELETE' })).resolves.toBeUndefined()
    respond({ code: 40001, message: '失败' })
    await expect(request('/x')).rejects.toBeInstanceOf(ApiError)
  })

  it('rejects a bare object unless the caller declares it raw', async () => {
    respond({ items: [] })
    await expect(request('/x')).rejects.toBeInstanceOf(ApiError)
    respond({ items: [] })
    await expect(request('/x', { raw: true })).resolves.toEqual({ items: [] })
  })

  it('unwraps a data-only body when declared', async () => {
    respond({ data: { id: 7 } })
    await expect(request('/x', { shape: 'data' })).resolves.toEqual({ id: 7 })
    respond({ id: 7 })
    await expect(request('/x', { shape: 'data' })).rejects.toBeInstanceOf(ApiError)
  })

  it('sends uploads as form data without forcing a JSON content type', async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ code: 0, data: {} })))
    vi.stubGlobal('fetch', fetchMock)
    const form = new FormData()
    form.append('purpose', 'submission')
    await request('/files/upload', { body: form })
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1]
    expect(init.method).toBe('POST')
    expect(init.body).toBe(form)
    expect((init.headers as Record<string, string>)['Content-Type']).toBeUndefined()
  })

  it('still rejects non-object bodies in raw mode', async () => {
    respond('text')
    await expect(request('/x', { raw: true })).rejects.toBeInstanceOf(ApiError)
  })
})

describe('login errors', () => {
  it('never says whether the account exists when the password is wrong', () => {
    expect(loginError(new ApiError(401, 'invalid credentials'))).toBe(
      '邮箱或密码不正确，请检查后重试。',
    )
  })

  it('relays the Chinese reason for a blocked account, never English internals', () => {
    expect(loginError(new ApiError(403, '账号已停用，请联系管理员。'))).toBe(
      '账号已停用，请联系管理员。',
    )
    expect(loginError(new ApiError(403, 'user inactive'))).toBe(
      '当前账号暂时无法登录，请联系管理员。',
    )
  })

  it('maps 401, 413 and network status 0 to helpful Chinese messages', () => {
    expect(apiMessage(new ApiError(401), 'fallback')).toContain('登录已过期')
    expect(apiMessage(new ApiError(413), 'fallback')).toContain('大小上限')
    expect(apiMessage(new ApiError(0), 'fallback')).toContain('网络不可用')
  })
})
