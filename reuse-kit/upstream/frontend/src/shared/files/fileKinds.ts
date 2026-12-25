/**
 * 附件的类型标（方案甲「文件卡片」，用户 2026-11-16 选定）：按文件名给出短标签与颜色。
 * 只用于显示；能否上传、实际类型由后端按内容判断。
 */
export type FileTone =
  | 'hdl'
  | 'constraint'
  | 'log'
  | 'code'
  | 'text'
  | 'pdf'
  | 'doc'
  | 'sheet'
  | 'slide'
  | 'wave'
  | 'zip'
  | 'image'
  | 'other'

const GROUPS: [FileTone, string[]][] = [
  ['hdl', ['v', 'sv', 'vh', 'svh', 'vhd', 'vhdl']],
  ['constraint', ['xdc', 'sdc', 'ucf', 'tcl']],
  ['log', ['log', 'rpt']],
  ['code', ['c', 'cc', 'cpp', 'h', 'hpp', 'py', 'm', 'ipynb', 'mem', 'hex', 'coe']],
  ['text', ['txt', 'md', 'json', 'yaml', 'yml', 'toml', 'csv', 'ini', 'cfg']],
  ['pdf', ['pdf']],
  ['doc', ['docx', 'doc']],
  ['sheet', ['xlsx', 'xls']],
  ['slide', ['pptx', 'ppt']],
  ['wave', ['vcd']],
  ['zip', ['zip']],
  ['image', ['jpg', 'jpeg', 'png', 'webp', 'gif', 'bmp']],
]

export function extensionOf(name: string): string {
  const base = name.split(/[\\/]/).pop() ?? ''
  const dot = base.lastIndexOf('.')
  return dot > 0 ? base.slice(dot + 1).toLowerCase() : ''
}

export function toneOf(name: string): FileTone {
  const ext = extensionOf(name)
  for (const [tone, list] of GROUPS) if (list.includes(ext)) return tone
  // Makefile、CMakeLists.txt 之类没有扩展名的文本。
  if (!ext && /^(makefile|dockerfile|readme)$/i.test(name.split(/[\\/]/).pop() ?? '')) return 'text'
  return 'other'
}

/** 类型标上的短字：Verilog 等用扩展名，文档用通用缩写。 */
export function badgeOf(name: string): string {
  const ext = extensionOf(name)
  const tone = toneOf(name)
  if (tone === 'pdf') return 'PDF'
  if (tone === 'doc') return 'DOC'
  if (tone === 'sheet') return 'XLS'
  if (tone === 'slide') return 'PPT'
  if (tone === 'zip') return 'ZIP'
  if (tone === 'wave') return 'VCD'
  if (tone === 'log') return 'LOG'
  if (tone === 'image') return 'IMG'
  if (!ext) return 'TXT'
  return ext.length <= 4 ? `.${ext}` : ext.slice(0, 4).toUpperCase()
}

/** 文件大小：KB / MB，保留一位小数。 */
export function sizeText(bytes: number | null | undefined): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1).replace(/\.0$/, '')} KB`
  return `${(bytes / 1024 / 1024).toFixed(1).replace(/\.0$/, '')} MB`
}

/** 代码、日志、约束、文本可以在页面里带行号查看；其余只能下载。 */
export function previewable(name: string): boolean {
  return ['hdl', 'constraint', 'log', 'code', 'text'].includes(toneOf(name))
}
