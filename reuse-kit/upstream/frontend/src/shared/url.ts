/** 仅允许 https 外链，阻断 javascript:/data:/http: 等不安全协议。 */
export function safeHttpsUrl(value: string | null | undefined): string | null {
  if (!value) return null
  try {
    const parsed = new URL(value)
    return parsed.protocol === 'https:' ? parsed.href : null
  } catch {
    return null
  }
}
