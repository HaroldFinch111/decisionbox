export interface Evidence {
  document_id: string
  document_title: string
  segment_id: string
  ordinal: number
  page: number | null
  quote: string
  start: number
  end: number
  normalized_hash: string
}
export interface Candidate {
  id: string
  claim: string
  paraphrase: string
  relevance: string
  conditions: string
  limitations: string
  relation: string
  uncertainty: string
  inference: string
  evidence: Evidence
}
export interface Coverage {
  processed: number
  total: number
  completed_batches: number
  total_batches: number
  complete: boolean
  warnings?: string[]
}
export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
  document_ids?: string[]
  candidates?: Candidate[]
  coverage?: Coverage | null
  error?: string
  state?: string
  job_id?: string
}
export interface Material {
  id: string
  conversation_id: string
  title: string
  source: string
  filename: string
  size: number
  warnings: string[]
  coverage: { characters: number; segments: number }
  text?: string
  segments?: {
    id: string
    ordinal: number
    page: number | null
    text: string
    start: number
    end: number
  }[]
}
export interface Conversation {
  id: string
  domain_id: string
  title: string
  created_at: string
  updated_at: string
}
export interface Job {
  id: string
  kind: string
  state: string
  error: string
  coverage: Coverage
  draft_id?: string
}
export interface Rule {
  id: string
  instruction: string
  draft_id: string
}
export interface Domain {
  id: string
  name: string
  subtitle: string
  instruction: string
  knowledge_revision: number
  rule_revision: number
  rules: Rule[]
  improvement_paused: boolean
  knowledge_count: number
}
export interface Knowledge {
  id: string
  title: string
  content: string
  conditions: string
  uncertainty: string
  conflicts?: string
  verification: string
  sources: { conversation_id: string; candidate_id: string; evidence: Evidence }[]
  confirmed_at: string
}
export interface Change {
  action: 'add' | 'update'
  target_id: string | null
  title: string
  content: string
  conditions: string
  uncertainty: string
  conflicts: string
  rationale: string
  candidate_ids: string[]
}
export interface Draft {
  id: string
  kind: 'fusion' | 'rule'
  state: string
  conversation_id: string
  summary: string
  changes?: Change[]
  selected?: Candidate[]
  knowledge_revision?: number
  rule_revision?: number
  instruction?: string
  examples?: string[]
  created_at: string
}
export interface Feedback {
  id: string
  message_id: string
  candidate_id: string | null
  kind: string
  reason: string
}
export interface ConversationDetail extends Conversation {
  messages: Message[]
  materials: Material[]
  jobs: Job[]
  drafts: Draft[]
  feedback: Feedback[]
}
export interface DomainDetail extends Domain {
  knowledge: Knowledge[]
  drafts: Draft[]
  feedback_count: number
  history: {
    id: string
    revision: number
    reason: string
    entries: Knowledge[]
    created_at: string
  }[]
  rule_history: {
    id: string
    revision: number
    rules: Rule[]
    reason: string
    created_at: string
  }[]
}
export interface Settings {
  mode: 'local' | 'api'
  api_base: string
  model: string
  has_key: boolean
  storage: string
}
