<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, useId } from 'vue'
import { X } from 'lucide-vue-next'
defineProps<{ title: string; wide?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
const headingId = useId()
let prior: HTMLElement | null = null
onMounted(() => {
  prior = document.activeElement as HTMLElement
  dialog.value?.showModal()
})
onBeforeUnmount(() => {
  dialog.value?.close()
  prior?.focus()
})
</script>
<template>
  <dialog
    ref="dialog"
    :class="['modal', { wide }]"
    :aria-labelledby="headingId"
    @cancel.prevent="emit('close')"
    @click="
      (e) => {
        if (e.target === dialog) emit('close')
      }
    "
  >
    <header class="modal-header">
      <h2 :id="headingId">{{ title }}</h2>
      <button class="icon-button" aria-label="关闭面板" title="关闭" @click="emit('close')">
        <X :size="20" />
      </button>
    </header>
    <div class="modal-body"><slot /></div>
    <footer v-if="$slots.footer" class="modal-footer"><slot name="footer" /></footer>
  </dialog>
</template>
