export interface ProfileEntry {
  id: string
  category: string
  content: string
  scope: string
  is_demo: boolean
  source?: string
  confirmed?: boolean
  updated_at?: string
}
export interface Profile {
  revision: number
  created_at: string
  entries: ProfileEntry[]
}
export interface Judgment {
  status: string | null
  reason: string
  correction: string
  feedback_use_consent: boolean
}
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
  segment_id: string
  quote: string
  relevance: string
  conditions: string
  limitations: string
  relation: string
  uncertainty: string
  evidence: Evidence
  mode: string
  profile_revision: number
  revision: number
  judgment: Judgment | null
  run_id: string
  created_at: string
}
export interface Segment {
  id: string
  ordinal: number
  page: number | null
  text: string
  start: number
  end: number
}
export interface Document {
  id: string
  task_id: string
  title: string
  source: string
  filename: string
  kind: string
  size: number
  text: string
  segments: Segment[]
  warnings: string[]
  created_at: string
  coverage: { characters: number; segments: number; complete: boolean }
}
export interface Run {
  id: string
  state: string
  mode: string
  error: string
  candidate_count: number
  created_at: string
}
export interface Proposal {
  id: string
  task_id: string
  revision: number
  profile_revision: number
  title: string
  content: string
  conditions: string
  status: string
  state: string
  candidates: Candidate[]
  created_at: string
}
export interface Task {
  id: string
  title: string
  question: string
  context: string
  is_demo: boolean
  created_at: string
  updated_at: string
  candidate_count: number
  reviewed_count: number
  document_count: number
  documents: Document[]
  candidates: Candidate[]
  runs: Run[]
  proposals: Proposal[]
}
export interface Validation {
  id: string
  context: string
  action: string
  observation: string
  conclusion: string
  limitations: string
  created_at: string
}
export interface Experience extends Proposal {
  confirmed_at: string
  validations: Validation[]
  history: {
    revision: number
    title: string
    content: string
    conditions: string
    status: string
    changed_at: string
  }[]
}
export interface Settings {
  mode: string
  api_base: string
  model: string
  has_key: boolean
  storage: string
}
export interface Preview {
  digest: string
  mode: string
  destination: string
  model: string
  documents: { id: string; title: string; characters: number }[]
  profile_revision: number
  profile_entries: number
  feedback_count: number
  characters: number
  payload_characters: number
  scope: string
}
export interface History {
  id: number
  kind: string
  created_at: string
  data: Record<string, unknown>
}
