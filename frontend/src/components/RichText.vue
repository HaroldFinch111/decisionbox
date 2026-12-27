<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ text: string }>()
const blocks = computed(() => {
  const output: { kind: string; text: string; parts: { kind: string; text: string }[] }[] = []
  let code: string[] | null = null
  for (const line of props.text.split('\n')) {
    if (line.startsWith('```')) {
      if (code) {
        output.push({ kind: 'code', text: code.join('\n'), parts: [] })
        code = null
      } else code = []
      continue
    }
    if (code) {
      code.push(line)
      continue
    }
    if (!line.trim()) {
      output.push({ kind: 'space', text: '', parts: [] })
      continue
    }
    const kind = /^#{1,4}\s/.test(line) ? 'heading' : /^[-*]\s/.test(line) ? 'item' : 'text'
    const text = kind === 'text' ? line : line.replace(/^(#{1,4}|[-*])\s/, '')
    const parts = text
      .split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
      .filter(Boolean)
      .map((t) => ({
        kind: t.startsWith('**') ? 'bold' : t.startsWith('`') ? 'inline' : 'text',
        text: t.startsWith('**') ? t.slice(2, -2) : t.startsWith('`') ? t.slice(1, -1) : t,
      }))
    output.push({ kind, text, parts })
  }
  if (code) output.push({ kind: 'code', text: code.join('\n'), parts: [] })
  return output
})
</script>
<template>
  <div class="rich-text">
    <template v-for="(block, index) in blocks" :key="index">
      <pre v-if="block.kind === 'code'"><code>{{ block.text }}</code></pre>
      <div v-else-if="block.kind === 'space'" class="paragraph-gap" />
      <component
        :is="block.kind === 'heading' ? 'h3' : 'p'"
        v-else
        :class="{ 'list-line': block.kind === 'item' }"
        ><template v-for="(part, p) in block.parts" :key="p"
          ><strong v-if="part.kind === 'bold'">{{ part.text }}</strong
          ><code v-else-if="part.kind === 'inline'">{{ part.text }}</code
          ><template v-else>{{ part.text }}</template></template
        ></component
      >
    </template>
  </div>
</template>
