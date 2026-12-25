// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import TaskView from './TaskView.vue'
import ExperiencesView from './ExperiencesView.vue'
const { request } = vi.hoisted(() => ({ request: vi.fn() }))
vi.mock('../shared/api/http', () => ({
  request,
  apiMessage: () => '测试错误',
  requestBlob: vi.fn(),
  uploadForm: vi.fn(),
}))
let wrapper: ReturnType<typeof mount> | undefined
beforeEach(() => {
  request.mockReset()
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  Element.prototype.scrollIntoView = () => {}
})
afterEach(() => wrapper?.unmount())
function fixture() {
  const candidate = {
    id: 'candidate-1',
    claim: '读完一节后，合上资料解释概念。',
    paraphrase: '读完一节后，合上资料解释概念。',
    segment_id: 'doc:1',
    quote: '读完一节后，合上资料解释概念。',
    relevance: '待核对',
    conditions: '先试用一周',
    limitations: '效果尚未验证',
    relation: 'outside',
    uncertainty: '需要实践',
    evidence: {
      document_id: 'doc',
      document_title: '演示资料',
      segment_id: 'doc:1',
      ordinal: 1,
      page: null,
      quote: '读完一节后，合上资料解释概念。',
      start: 0,
      end: 18,
      normalized_hash: 'hash',
    },
    mode: 'local',
    profile_revision: 1,
    revision: 1,
    judgment: null,
    run_id: 'run-1',
    created_at: '2026-12-25T00:00:00Z',
  }
  const task = {
    id: 'task-1',
    title: '学习方法任务',
    question: '如何改善回忆？',
    context: '原创示例',
    is_demo: true,
    created_at: '2026-12-25T00:00:00Z',
    documents: [
      {
        id: 'doc',
        title: '演示资料',
        kind: 'txt',
        coverage: { characters: 30, complete: true },
        filename: 'demo.txt',
      },
    ],
    candidates: [candidate],
    runs: [{ id: 'run-1', state: 'succeeded', mode: 'local', created_at: '' }],
    proposals: [],
  }
  return task
}
async function open() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/tasks', component: { template: '<div>任务列表</div>' } },
      { path: '/profile', component: { template: '<div>画像</div>' } },
      { path: '/experiences', component: { template: '<div>经验列表</div>' } },
      { path: '/tasks/:id', component: TaskView },
      { path: '/experiences/:id', component: ExperiencesView },
    ],
  })
  await router.push('/tasks/task-1')
  await router.isReady()
  wrapper = mount({ template: '<RouterView />' }, { global: { plugins: [router] } })
  await flushPromises()
  return { wrapper, router }
}
describe('审阅闭环的页面交互', () => {
  it('经过判断、对照、草案和显式确认后进入经验详情', async () => {
    const task = fixture()
    let proposal: Record<string, unknown> | undefined,
      confirmationCount = 0
    request.mockImplementation(
      async (path: string, options: { body?: Record<string, unknown> } = {}) => {
        if (path === '/tasks/task-1') return structuredClone(task)
        if (path === '/candidates/candidate-1/judgment') {
          Object.assign(task.candidates[0], { revision: 2, judgment: options.body })
          return structuredClone(task.candidates[0])
        }
        if (path === '/tasks/task-1/compare')
          return {
            profiles: [
              {
                revision: 1,
                entries: [
                  { id: 'p', category: 'method', content: '示例方法是重读笔记', is_demo: true },
                ],
              },
            ],
            candidates: structuredClone(task.candidates),
            guidance: '请自主对照',
            experiment: '试用一周',
          }
        if (path === '/tasks/task-1/proposals') {
          proposal = {
            id: 'proposal-1',
            ...options.body,
            revision: 1,
            profile_revision: 1,
            candidates: structuredClone(task.candidates),
            state: 'draft',
          }
          return proposal
        }
        if (path === '/proposals/proposal-1/confirm') {
          confirmationCount++
          return { id: 'experience-1' }
        }
        if (path === '/experiences/experience-1')
          return {
            ...proposal,
            id: 'experience-1',
            task_id: 'task-1',
            confirmed_at: '2026-12-25T00:00:00Z',
            history: [],
            validations: [],
          }
        throw new Error('unexpected ' + path)
      },
    )
    const { wrapper, router } = await open()
    expect(wrapper.text()).toContain('规则模式仅按段落取样')
    await wrapper.find('.judgment-options button').trigger('click')
    await flushPromises()
    await wrapper.find('.candidate-select input').setValue(true)
    await wrapper.find('.selection-bar .button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('示例方法是重读笔记')
    await wrapper.find('.integration-form input').setValue('尝试闭卷回忆')
    await wrapper.find('.integration-form .button.primary').trigger('click')
    await flushPromises()
    expect(confirmationCount).toBe(0)
    const dialog = wrapper.find('dialog[open]')
    expect(dialog.text()).toContain('这条经验，由你确认')
    expect(dialog.text()).toContain('待验证假设')
    await dialog.find('.confirm__ok').trigger('click')
    await flushPromises()
    expect(confirmationCount).toBe(1)
    expect(router.currentRoute.value.path).toBe('/experiences/experience-1')
    expect(wrapper.text()).toContain('尝试闭卷回忆')
    expect(wrapper.text()).toContain('保留的原文依据')
  })
  it('云端模式展示发送范围，未同意前不发起提取', async () => {
    const task = fixture()
    request.mockImplementation(async (path: string) => {
      if (path === '/tasks/task-1') return task
      if (path === '/tasks/task-1/analysis-preview')
        return {
          mode: 'api',
          digest: 'snapshot',
          destination: 'example.invalid',
          model: 'test-model',
          documents: [{ id: 'doc', title: '演示资料', characters: 30 }],
          profile_revision: 1,
          profile_entries: 5,
          feedback_count: 0,
          characters: 30,
          payload_characters: 1500,
          scope: '当前问题、画像与资料正文',
        }
      throw new Error('unexpected ' + path)
    })
    const { wrapper } = await open()
    await wrapper.find('.review-toolbar .button').trigger('click')
    await flushPromises()
    const dialog = wrapper.find('dialog[open]')
    expect(dialog.text()).toContain('example.invalid')
    expect(dialog.text()).toContain('画像与资料正文')
    expect(dialog.find('.confirm__ok').attributes('disabled')).toBeDefined()
    expect(request.mock.calls.some((c) => c[0] === '/tasks/task-1/runs')).toBe(false)
    await dialog.find('.confirm__cancel').trigger('click')
    await flushPromises()
    expect(wrapper.find('dialog[open]').exists()).toBe(false)
  })
})
