// @vitest-environment jsdom
import { mount, flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CandidateCard from './CandidateCard.vue'
import type { Candidate } from '../types'
const { request } = vi.hoisted(() => ({ request: vi.fn() }))
vi.mock('../shared/api/http', () => ({ request, apiMessage: () => '操作失败' }))
const candidate: Candidate = {
  id: 'c1',
  claim: '闭卷解释一个概念。',
  paraphrase: '闭卷解释一个概念。',
  segment_id: 'd1:1',
  quote: '闭卷解释一个概念。',
  relevance: '关联待判断',
  conditions: '结合实际时间',
  limitations: '未验证',
  relation: 'outside',
  uncertainty: '需要试验',
  evidence: {
    document_id: 'd1',
    document_title: '原创资料',
    segment_id: 'd1:1',
    ordinal: 1,
    page: null,
    quote: '闭卷解释一个概念。',
    start: 0,
    end: 9,
    normalized_hash: 'hash',
  },
  mode: 'local',
  profile_revision: 1,
  revision: 1,
  judgment: null,
  run_id: 'r1',
  created_at: '',
}
beforeEach(() => request.mockReset())
describe('候选审阅', () => {
  it('提供六个判断状态并保留摘录', () => {
    const wrapper = mount(CandidateCard, { props: { candidate, index: 1, selected: false } })
    expect(wrapper.findAll('.judgment-options button')).toHaveLength(6)
    expect(wrapper.find('blockquote').text()).toContain('闭卷解释一个概念。')
    expect(wrapper.text()).toContain('规则取样')
  })
  it('带版本保存判断并通知页面', async () => {
    const updated = {
      ...candidate,
      revision: 2,
      judgment: { status: 'useful', reason: '', correction: '', feedback_use_consent: false },
    }
    request.mockResolvedValue(updated)
    const wrapper = mount(CandidateCard, { props: { candidate, index: 1, selected: false } })
    await wrapper.find('.judgment-options button').trigger('click')
    await flushPromises()
    expect(request.mock.calls[0][1].body.expected_revision).toBe(1)
    expect(request.mock.calls[0][1].body.status).toBe('useful')
    expect(wrapper.emitted('updated')?.[0]).toEqual([updated])
  })
  it('选择与原文核对各自发出事件', async () => {
    const wrapper = mount(CandidateCard, { props: { candidate, index: 1, selected: false } })
    await wrapper.find('.candidate-select input').setValue(true)
    await wrapper.find('.source-link').trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual(['c1'])
    expect(wrapper.emitted('source')?.[0]).toEqual([candidate])
  })
})
