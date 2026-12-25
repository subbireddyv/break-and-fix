export type Service = 'inventory' | 'orders' | 'payments'

export interface Choices {
  complaint: string
  causes: Record<string, string>
  services: string[]
  fixes: Record<string, string>
  fix_effects: Record<string, string>
  not_sure: string
  no_problem: string
  no_service: string
  no_fix: string
  model: string
  seconds_to_answer: number
}

export interface Answer {
  cause: string
  service: string
  fix: string
}

export interface Metric {
  name: string
  description: string
  start: number
  step: number
  series: Partial<Record<Service, (number | null)[]>>
}

/** Milliseconds, service, level, text, trace id. */
export type LogLine = [number, Service, string, string, string | null]
/** Milliseconds, service, name, duration in milliseconds, database query, error. */
export type TraceStep = [number, Service, string, number, string | null, string | null]

export interface Trace {
  id: string
  steps: TraceStep[]
}

export interface Evidence {
  start: number
  end: number
  metrics: Metric[]
  logs: LogLine[]
  traces: Trace[]
}

export interface Clue {
  text: string
  metric?: string
  service?: Service
  logs?: { service: Service; level: string | null }
}

export interface Score {
  cause_right: boolean
  /** Unknown until the repair step is over. */
  fix_right: boolean | null
  seconds: number | null
}

export interface AgentAnswer extends Answer {
  confidence: string
  explanation: string
  evidence: { result_id: string; quote: string; meaning?: string }[]
}

export interface AgentResult extends Score {
  answer: AgentAnswer | null
  outcome: string | null
  steps: { result_id: string; tool: string; arguments: Record<string, unknown> }[]
  removed_evidence: number | null
  requests: number | null
  model: string | null
}

export interface TriedFix {
  attempt: number
  fix: string
  worked: boolean
  detail: string
  result: 'checking' | 'recovered' | 'not-recovered'
  seconds?: number
}

export type Winner = 'visitor' | 'agent' | 'tie' | 'nobody' | 'no-contest'

export interface Result {
  step: 'repairing' | 'finished'
  fixes: TriedFix[]
  fix_is_running: boolean
  can_try_a_fix: boolean
  max_fixes: number
  repaired_by: string | null
  live: { problems: string[] | null; metrics: Metric[] } | null
  seconds_left?: number
  broke_at: number
  truth: { cause: string; service: Service; clues: Clue[]; fix?: string; what_happened?: string }
  visitor: Score & { answer: Answer }
  agent: AgentResult
  winner?: Winner
  ended_by_time_limit?: boolean
}

interface Common {
  model: string | null
  ready: boolean
  notice: string | null
  kind?: 'visitor' | 'test'
}

export type State = Common &
  (
    | { step: 'start'; normal_seconds: number; normal_seconds_needed: number }
    | { step: 'busy' }
    | { step: 'getting-ready'; seconds_left: number }
    | { step: 'investigating'; seconds_left: number }
    | { step: 'waiting-for-agent'; answer: Answer }
    | Result
  )

export class NotPossible extends Error {}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const options = body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
  const response = await fetch(`/api/${path}`, options)
  if (response.status === 409) throw new NotPossible()
  if (!response.ok) throw new Error(`The server answered ${response.status}`)
  return response.json()
}

export const api = {
  state: () => request<State>('state'),
  choices: () => request<Choices>('choices'),
  evidence: () => request<Evidence>('evidence'),
  start: (kind: 'visitor' | 'test') => request<State>('start', { kind }),
  answer: (answer: Answer) => request<State>('answer', answer),
  approveFix: (attempt: number, fix: string) => request<State>('fix', { attempt, fix }),
  leave: () => request<State>('leave', {}),
}
