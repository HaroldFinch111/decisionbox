import { ref } from 'vue'

export type Appearance = 'light' | 'dark'
export const APPEARANCE_KEY = 'decisionbox-appearance'
export const appearance = ref<Appearance>('light')
export const appearancePersisted = ref(true)

function applyAppearance(value: Appearance) {
  appearance.value = value
  document.documentElement.dataset.appearance = value
  document.documentElement.style.colorScheme = value
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute('content', value === 'light' ? '#ffffff' : '#212121')
}

export function initializeAppearance() {
  let saved: string | null = null
  appearancePersisted.value = true
  try {
    saved = window.localStorage.getItem(APPEARANCE_KEY)
  } catch {
    appearancePersisted.value = false
  }
  applyAppearance(saved === 'dark' ? 'dark' : 'light')
}

export function setAppearance(value: Appearance) {
  applyAppearance(value)
  try {
    window.localStorage.setItem(APPEARANCE_KEY, value)
    appearancePersisted.value = true
  } catch {
    // A browser storage restriction must not prevent changing the current page.
    appearancePersisted.value = false
  }
}
