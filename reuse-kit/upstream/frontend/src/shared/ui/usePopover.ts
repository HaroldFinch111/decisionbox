import { onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'

/**
 * 顶栏弹出面板的通用行为：点外面或按 Esc 关闭，换页时自动收起；
 * 按 Esc 关闭后把焦点还给触发按钮，键盘用户不会迷失位置。
 */
export function usePopover(
  root: Ref<HTMLElement | undefined>,
  trigger: Ref<HTMLElement | undefined>,
) {
  const open = ref(false)
  const route = useRoute()

  function close(restoreFocus = false) {
    if (!open.value) return
    open.value = false
    if (restoreFocus) trigger.value?.focus()
  }
  function toggle() {
    open.value = !open.value
  }
  function onKeydown(event: KeyboardEvent) {
    if (event.key === 'Escape') close(true)
  }
  function onPointer(event: PointerEvent) {
    if (open.value && !root.value?.contains(event.target as Node)) close()
  }

  watch(
    () => route.fullPath,
    () => close(),
  )
  onMounted(() => {
    document.addEventListener('keydown', onKeydown)
    document.addEventListener('pointerdown', onPointer)
  })
  onBeforeUnmount(() => {
    document.removeEventListener('keydown', onKeydown)
    document.removeEventListener('pointerdown', onPointer)
  })
  return { open, toggle, close }
}
