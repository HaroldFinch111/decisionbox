import { describe, expect, it } from 'vitest'
import { safeHttpsUrl } from '../url'

describe('safeHttpsUrl', () => {
  it('只放行合法 https 链接并拦截危险或非加密协议', () => {
    expect(safeHttpsUrl('https://docs.amd.com/r/en-US/ug901')).toBe(
      'https://docs.amd.com/r/en-US/ug901',
    )
    expect(safeHttpsUrl('http://docs.amd.com/r/en-US/ug901')).toBeNull()
    expect(safeHttpsUrl('javascript:alert(1)')).toBeNull()
    expect(safeHttpsUrl('data:text/html,<script>alert(1)</script>')).toBeNull()
    expect(safeHttpsUrl('')).toBeNull()
    expect(safeHttpsUrl(null)).toBeNull()
    expect(safeHttpsUrl('not a url')).toBeNull()
  })
})
