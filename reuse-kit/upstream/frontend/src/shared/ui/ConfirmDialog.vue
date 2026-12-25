<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

/**
 * 确认对话框：使用原生 dialog，打开时焦点落在「取消」上，Esc 或点「取消」关闭。
 * 用于开始作答、交卷等不可撤销的操作。
 */
const props = defineProps<{
  open: boolean
  title: string
  confirmText: string
  busy?: boolean
  danger?: boolean
  /** 确认前还需满足的条件（如输入班级名称）未满足时禁用确认按钮。 */
  disabled?: boolean
  /** 表单较多的对话框（如发布设置）用宽版。 */
  wide?: boolean
  /** 左侧按钮的文字，默认「取消」；操作已经做完、只剩关闭时用「关闭」。 */
  cancelText?: string
}>()
const emit = defineEmits<{ confirm: []; cancel: [] }>()

const dialog = ref<HTMLDialogElement>()
const cancelButton = ref<HTMLButtonElement>()

function sync(value: boolean) {
  const element = dialog.value
  if (!element) return
  if (value && !element.open) {
    element.showModal?.()
    cancelButton.value?.focus()
  } else if (!value && element.open) element.close?.()
}
watch(() => props.open, sync)
onMounted(() => sync(props.open))
</script>

<template>
  <dialog
    ref="dialog"
    class="confirm"
    :class="{ 'confirm--wide': wide }"
    :aria-label="title"
    @cancel.prevent="!busy && emit('cancel')"
  >
    <h2 class="confirm__title">{{ title }}</h2>
    <div class="confirm__body"><slot /></div>
    <div class="confirm__actions">
      <button
        ref="cancelButton"
        type="button"
        class="confirm__cancel"
        :disabled="busy"
        @click="emit('cancel')"
      >
        {{ cancelText ?? '取消' }}
      </button>
      <button
        type="button"
        class="confirm__ok"
        :class="{ 'confirm__ok--danger': danger }"
        :disabled="busy || disabled"
        :aria-busy="busy"
        @click="emit('confirm')"
      >
        {{ busy ? '请稍候…' : confirmText }}
      </button>
    </div>
  </dialog>
</template>

<style scoped>
.confirm {
  width: min(460px, calc(100vw - 32px));
  padding: 24px;
  border: 0;
  border-radius: 20px;
  background: white;
  box-shadow: 0 40px 90px -30px rgb(28 39 92 / 50%);
  color: var(--color-ink);
  max-height: calc(100dvh - 32px);
  overflow: auto;
  overscroll-behavior: contain;
}
.confirm--wide {
  width: min(500px, calc(100vw - 32px));
}
.confirm::backdrop {
  background: rgb(38 52 84 / 40%);
}
.confirm[open] {
  animation: confirm-in 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}
@keyframes confirm-in {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.98);
  }
}
.confirm__title {
  margin-bottom: 10px;
  font-size: 18px;
  font-weight: 800;
}
.confirm__body {
  color: var(--color-ink-soft);
  font-size: 14px;
  line-height: 1.8;
}
.confirm__body :deep(ul) {
  margin: 8px 0 0;
  padding-left: 20px;
}
.confirm__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}
.confirm__cancel,
.confirm__ok {
  height: 40px;
  padding: 0 18px;
  border-radius: 11px;
  font-size: 14px;
  font-weight: 800;
}
.confirm__cancel {
  border: 1px solid #dfe5f3;
  background: white;
  color: var(--color-ink-soft);
}
.confirm__ok {
  border: 0;
  background: var(--brand-gradient);
  color: white;
}
.confirm__ok--danger {
  background: linear-gradient(135deg, #e5484d, #c53349);
}
.confirm__ok:disabled,
.confirm__cancel:disabled {
  opacity: 0.6;
}
@media (prefers-reduced-motion: reduce) {
  .confirm[open] {
    animation: none;
  }
}
</style>
