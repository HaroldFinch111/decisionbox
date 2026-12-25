import { ref, shallowRef } from 'vue'
import { apiMessage } from './http'

/** 页面区块的数据加载状态；错误只显示经过整理的中文说明。 */
export function useAsync<T>(load: () => Promise<T>, fallback = '暂时无法获取数据，请稍后重试。') {
  const data = shallowRef<T | null>(null)
  const loading = ref(true)
  const error = ref('')
  let seq = 0
  async function reload() {
    const mine = ++seq
    loading.value = true
    error.value = ''
    try {
      const value = await load()
      if (mine !== seq) return
      data.value = value
    } catch (reason) {
      if (mine !== seq) return
      error.value = apiMessage(reason, fallback)
    } finally {
      if (mine === seq) loading.value = false
    }
  }
  void reload()
  return { data, loading, error, reload }
}
