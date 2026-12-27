// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  APPEARANCE_KEY,
  appearance,
  appearancePersisted,
  initializeAppearance,
  setAppearance,
} from './appearance'

beforeEach(() => {
  window.localStorage.clear()
  document.head.innerHTML = '<meta name="theme-color" content="#ffffff">'
  initializeAppearance()
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('manual appearance', () => {
  it('defaults to light without reading the operating system preference', () => {
    const matchMedia = vi.fn(() => ({ matches: true }))
    vi.stubGlobal('matchMedia', matchMedia)
    initializeAppearance()
    expect(appearance.value).toBe('light')
    expect(document.documentElement.dataset.appearance).toBe('light')
    expect(document.documentElement.style.colorScheme).toBe('light')
    expect(matchMedia).not.toHaveBeenCalled()
  })
  it('restores a saved dark appearance when the page initializes', () => {
    window.localStorage.setItem(APPEARANCE_KEY, 'dark')
    initializeAppearance()
    expect(appearance.value).toBe('dark')
    expect(document.documentElement.dataset.appearance).toBe('dark')
  })
  it.each(['system', 'invalid'])('falls back to light for unsupported choice %s', (saved) => {
    window.localStorage.setItem(APPEARANCE_KEY, saved)
    initializeAppearance()
    expect(appearance.value).toBe('light')
  })
  it('immediately switches the page, native controls and browser color, and remembers the choice', () => {
    for (const value of ['dark', 'light'] as const) {
      setAppearance(value)
      expect(appearance.value).toBe(value)
      expect(document.documentElement.dataset.appearance).toBe(value)
      expect(document.documentElement.style.colorScheme).toBe(value)
      expect(window.localStorage.getItem(APPEARANCE_KEY)).toBe(value)
      expect(document.querySelector('meta[name="theme-color"]')?.getAttribute('content')).toBe(
        value === 'light' ? '#ffffff' : '#212121',
      )
      expect(appearancePersisted.value).toBe(true)
    }
  })
  it('still starts in light when the browser blocks reading storage', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('Blocked', 'SecurityError')
    })
    expect(() => initializeAppearance()).not.toThrow()
    expect(appearance.value).toBe('light')
    expect(appearancePersisted.value).toBe(false)
  })
  it('still changes the current page and reports when storage cannot save', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Full', 'QuotaExceededError')
    })
    expect(() => setAppearance('dark')).not.toThrow()
    expect(appearance.value).toBe('dark')
    expect(document.documentElement.dataset.appearance).toBe('dark')
    expect(appearancePersisted.value).toBe(false)
  })
})
