import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiMessage, request } from './http'
afterEach(() => vi.unstubAllGlobals())
describe('本机请求适配', () => {
  it('携带本机标识并解开信封', async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ code: 0, data: { id: 'task' } }), { status: 200 }),
      )
    vi.stubGlobal('fetch', fetch)
    expect(await request('/tasks')).toEqual({ id: 'task' })
    expect(fetch.mock.calls[0][0]).toBe('/api/tasks')
    expect(fetch.mock.calls[0][1].headers['X-Decisionbox-Client']).toBe('local-web')
  })
  it('接受删除的空结果', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ code: 0 }))))
    expect(await request('/tasks/one', { method: 'DELETE' })).toBeUndefined()
  })
  it('展示后端中文冲突提示', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ detail: '画像已更新，请刷新后重试。' }), { status: 409 }),
        ),
    )
    try {
      await request('/profile')
      throw new Error('expected error')
    } catch (e) {
      expect(apiMessage(e, '失败')).toBe('画像已更新，请刷新后重试。')
    }
  })
  it('不将英文服务内部信息展示到页面', () => {
    expect(apiMessage(new ApiError(502, 'secret internal error'), '服务异常')).toBe('服务异常')
    expect(apiMessage(new Error('offline'), '失败')).toContain('连接超时')
  })
  it('拒绝错误信封', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ code: 1 }))))
    await expect(request('/tasks')).rejects.toBeInstanceOf(ApiError)
  })
})
