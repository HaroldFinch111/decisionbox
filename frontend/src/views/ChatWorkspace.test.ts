// @vitest-environment jsdom
import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ChatWorkspace from './ChatWorkspace.vue'
import RichText from '../components/RichText.vue'
import ModelSettings from '../components/ModelSettings.vue'
import { APPEARANCE_KEY, initializeAppearance } from '../appearance'
const { request } = vi.hoisted(() => ({ request: vi.fn() }))
vi.mock('../shared/api/http', () => ({
  request,
  requestBlob: vi.fn(),
  apiMessage: () => '测试请求失败',
}))
let wrapper: ReturnType<typeof mount> | undefined
const date = '2026-12-27T00:00:00Z'
const domains = [
  ['postgrad', '考研'],
  ['abroad', '留学'],
  ['eda', 'AI for EDA'],
].map(([id, name]) => ({
  id,
  name,
  subtitle: '从资料中形成自己的理解。',
  instruction: '保留条件和反例',
  knowledge_revision: 0,
  rule_revision: 0,
  rules: [],
  knowledge_count: 0,
  improvement_paused: false,
}))
const states = () =>
  domains.map((d) => ({
    ...d,
    knowledge: [],
    drafts: [],
    feedback_count: 0,
    history: [],
    rule_history: [],
  }))
const evidence = {
  document_id: 'doc-1',
  document_title: '原创资料',
  segment_id: 'doc-1:1',
  ordinal: 1,
  page: null,
  quote: '方法适用于短章节。',
  start: 0,
  end: 9,
  normalized_hash: 'hash',
}
const candidate = {
  id: 'candidate-1',
  claim: '保留适用条件',
  paraphrase: '原文建议短章节测试。',
  relevance: '与当前问题相关',
  conditions: '短章节',
  limitations: '未实践',
  relation: 'conditional',
  uncertainty: '待核对',
  inference: '可能耗时',
  evidence,
}
const conversation = {
  id: 'conversation-1',
  domain_id: 'postgrad',
  title: '原创对话',
  created_at: date,
  updated_at: date,
}
const material = {
  id: 'doc-1',
  conversation_id: 'conversation-1',
  title: '原创资料',
  source: '',
  filename: 'original.txt',
  size: 30,
  warnings: [],
  coverage: { characters: 9, segments: 1 },
  text: '方法适用于短章节。',
  segments: [
    { id: 'doc-1:1', ordinal: 1, page: null, text: '方法适用于短章节。', start: 0, end: 9 },
  ],
}
function fixture() {
  return {
    ...conversation,
    messages: [
      {
        id: 'message-1',
        role: 'assistant',
        content: '已处理原文片段。',
        created_at: date,
        candidates: [candidate],
        coverage: {
          processed: 1,
          total: 1,
          completed_batches: 1,
          total_batches: 1,
          complete: true,
        },
      },
    ],
    materials: [material],
    jobs: [],
    drafts: [],
    feedback: [],
  }
}
beforeEach(() => {
  window.localStorage.clear()
  initializeAppearance()
  request.mockReset()
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  Element.prototype.scrollIntoView = () => {}
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  request.mockImplementation(async (path: string, options?: { body?: unknown }) => {
    if (path === '/v3/domains') return structuredClone(domains)
    if (path === '/settings')
      return {
        mode: 'api',
        api_base: 'https://api.deepseek.com',
        model: 'deepseek-chat',
        has_key: true,
        storage: 'local-data',
      }
    if (path === '/v3/archive') return { task_count: 2 }
    const state = states().find((s) => path === `/v3/domains/${s.id}`)
    if (state) return structuredClone(state)
    if (path.endsWith('/conversations') && options?.body) return structuredClone(conversation)
    if (path === '/v3/domains/postgrad/conversations') return [structuredClone(conversation)]
    if (path.endsWith('/conversations')) return []
    if (path.endsWith('/conversations/conversation-1')) return structuredClone(fixture())
    if (path.endsWith('/materials/doc-1')) return structuredClone(material)
    if (path.endsWith('/turns'))
      return { id: 'job-1', kind: 'turn', state: 'queued', coverage: { total: 0 }, error: '' }
    if (path.endsWith('/fusion'))
      return {
        id: 'job-fusion',
        kind: 'fusion',
        state: 'queued',
        coverage: { total: 0 },
        error: '',
      }
    throw new Error(`Unhandled fixture ${path}`)
  })
})
afterEach(() => {
  wrapper?.unmount()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})
const click = async (text: string) => {
  const button = wrapper!.findAll('button').find((b) => b.text().includes(text))
  expect(button, `button ${text}`).toBeTruthy()
  await button!.trigger('click')
  await flushPromises()
}

describe('chat-first domain interface', () => {
  it('shows three fixed domains and an empty personal knowledge panel', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    expect(wrapper.findAll('.domain-nav button')).toHaveLength(3)
    expect(wrapper.text()).toContain('让资料，成为自己的收获。')
    expect(wrapper.text()).not.toContain('工作台')
    await wrapper.get('[aria-label="查看当前领域画像"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('给自己的理解，留一个位置。')
    expect(request.mock.calls.some((c) => c[0].includes('/confirm'))).toBe(false)
  })
  it('clears selected candidates and current chat when changing domains', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('原创对话')
    await click('选择此条')
    expect(wrapper.text()).toContain('已选择 1 条候选')
    await wrapper.findAll('.domain-nav button')[1]!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('保留适用条件')
    expect(wrapper.text()).not.toContain('已选择 1 条候选')
    expect(wrapper.text()).toContain('留学 · 你的领域 Agent')
  })
  it('opens exact quoted source and saved material library', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('原创对话')
    await wrapper.get('[aria-label="查看当前对话资料"]').trigger('click')
    await flushPromises()
    await click('原创资料')
    expect(wrapper.get('dialog').text()).toContain('规范化原文')
    expect(wrapper.get('.source-segment').text()).toContain(evidence.quote)
    await wrapper.get('dialog [aria-label="关闭面板"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('dialog h2').text()).toBe('当前对话资料')
  })
  it('submits only explicitly selected candidates for a draft without confirming', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('原创对话')
    await click('选择此条')
    await click('融合进我的画像')
    const calls = request.mock.calls.filter((c) => c[0].endsWith('/fusion'))
    expect(calls).toHaveLength(1)
    expect(calls[0]![1].body.candidate_ids).toEqual(['candidate-1'])
    expect(request.mock.calls.some((c) => c[0].includes('/confirm'))).toBe(false)
  })
  it('sends normal cloud chat without a per-message consent modal', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('聊一聊')
    await wrapper.get('#composer').setValue('请解释当前领域的一个问题')
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()
    const call = request.mock.calls.find((c) => c[0].endsWith('/turns'))
    expect(call?.[1].body.intent).toBe('chat')
    expect(call?.[1].body.content).toBe('请解释当前领域的一个问题')
    expect(wrapper.findAll('dialog')).toHaveLength(0)
  })
  it('keeps model configuration separate and never renders a saved key', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('设置与隐私')
    expect(wrapper.text()).toContain('不会自动读取网页')
    expect(wrapper.get<HTMLInputElement>('input[type=password]').element.value).toBe('')
    expect(wrapper.get('input[type=password]').attributes('placeholder')).toContain('留空保持不变')
    expect(request.mock.calls.some((c) => c[0].endsWith('/turns'))).toBe(false)
  })
  it('changes appearance independently from saving model settings and retains it when reopening settings', async () => {
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('设置与隐私')
    expect(
      wrapper.get<HTMLInputElement>('input[name="appearance"][value="light"]').element.checked,
    ).toBe(true)
    await wrapper.get('input[name="appearance"][value="dark"]').setValue(true)
    expect(document.documentElement.dataset.appearance).toBe('dark')
    expect(window.localStorage.getItem(APPEARANCE_KEY)).toBe('dark')
    await wrapper.get('dialog [aria-label="关闭面板"]').trigger('click')
    await click('设置与隐私')
    expect(
      wrapper.get<HTMLInputElement>('input[name="appearance"][value="dark"]').element.checked,
    ).toBe(true)
    await wrapper.get('input[name="appearance"][value="light"]').setValue(true)
    expect(document.documentElement.dataset.appearance).toBe('light')
    expect(request.mock.calls.some((c) => c[1]?.method === 'PUT' || c[0].endsWith('/turns'))).toBe(
      false,
    )
    expect(wrapper.text()).toContain('不跟随系统外观')
  })
  it('keeps appearance usable when model settings fail to load', async () => {
    request.mockRejectedValue(new Error('unavailable'))
    wrapper = mount(ModelSettings)
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(true)
    await wrapper.get('input[name="appearance"][value="dark"]').setValue(true)
    expect(document.documentElement.dataset.appearance).toBe('dark')
    expect(window.localStorage.getItem(APPEARANCE_KEY)).toBe('dark')
  })
  it('keeps a late source response out of a different domain', async () => {
    const handle = request.getMockImplementation()!
    let resolveSource: (value: unknown) => void = () => {}
    request.mockImplementation((path: string, options: unknown) =>
      path.endsWith('/materials/doc-1')
        ? new Promise((resolve) => {
            resolveSource = resolve
          })
        : handle(path, options),
    )
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('原创对话')
    await wrapper.get('blockquote .source-link').trigger('click')
    await wrapper.findAll('.domain-nav button')[1]!.trigger('click')
    await flushPromises()
    resolveSource(structuredClone(material))
    await flushPromises()
    expect(wrapper.find('dialog').exists()).toBe(false)
    expect(wrapper.text()).not.toContain(material.title)
    expect(wrapper.text()).toContain('留学 · 你的领域 Agent')
  })
  it('reuses the request id when submission succeeds but its response is lost', async () => {
    const handle = request.getMockImplementation()!
    let submissions = 0
    request.mockImplementation((path: string, options: unknown) => {
      if (path.endsWith('/turns') && ++submissions === 1)
        return Promise.reject(new Error('lost response'))
      return handle(path, options)
    })
    wrapper = mount(ChatWorkspace)
    await flushPromises()
    await click('聊一聊')
    await wrapper.get('#composer').setValue('解释当前领域的问题')
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()
    const calls = request.mock.calls.filter((c) => c[0].endsWith('/turns'))
    expect(calls).toHaveLength(2)
    expect(calls[0]![1].body.request_id).toBe(calls[1]![1].body.request_id)
  })
  it('contains keyboard focus in the narrow navigation drawer and restores it on escape', async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })),
    )
    wrapper = mount(ChatWorkspace, { attachTo: document.body })
    await flushPromises()
    const toggle = wrapper.get<HTMLButtonElement>('[aria-label="展开领域与对话导航"]')
    expect(toggle.attributes('aria-expanded')).toBe('false')
    await toggle.trigger('click')
    await flushPromises()
    const drawer = wrapper.get('aside[role="dialog"]')
    expect(drawer.attributes('aria-modal')).toBe('true')
    expect(wrapper.get('main').attributes('inert')).toBeDefined()
    const controls = drawer.findAll<HTMLButtonElement>('button:not(:disabled)')
    const first = controls[0]!,
      last = controls[controls.length - 1]!
    expect(document.activeElement).toBe(first.element)
    last.element.focus()
    await last.trigger('keydown', { key: 'Tab' })
    expect(document.activeElement).toBe(first.element)
    await first.trigger('keydown', { key: 'Tab', shiftKey: true })
    expect(document.activeElement).toBe(last.element)
    await last.trigger('keydown', { key: 'Escape' })
    await flushPromises()
    expect(wrapper.get('main').attributes('inert')).toBeUndefined()
    expect(document.activeElement).toBe(toggle.element)
    expect(toggle.attributes('aria-expanded')).toBe('false')
  })
})

describe('safe text rendering', () => {
  it('renders model HTML as text without executable elements', () => {
    const view = mount(RichText, {
      props: { text: '<img src=x onerror="alert(1)">\n**重点** `code`' },
    })
    expect(view.find('img').exists()).toBe(false)
    expect(view.find('strong').text()).toBe('重点')
    expect(view.find('code').text()).toBe('code')
    view.unmount()
  })
})
