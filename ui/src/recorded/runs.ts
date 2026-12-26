import type { Choices } from '../api'
import saved from '../../recorded/results.json'

/** One run of the agent. Written by evals/public.py from the saved runs. */
export interface Run {
  round?: number
  problem?: string | null
  at: string
  model: string | null
  seconds: number | null
  /** Null on a store without a failure. */
  truth: { cause: string; service: string; fix: string } | null
  cause: string | null
  service: string | null
  fix: string | null
  confidence: string | null
  cause_right: boolean | null
  fix_right: boolean | null
}

export interface Totals {
  runs: number
  not_sure: number
  no_answer: number
  cause_right: number
  fix_right: number
  cause_wrong_but_sure: number
  fix_wrong_but_sure: number
}

export interface Group {
  name: string
  note: string
  totals: Totals
  runs: Run[]
}

export const results = saved as unknown as { groups: Group[]; current: Totals; total: Totals; causes: Record<string, string>; fixes: Record<string, string> }

export const group = (name: string) => results.groups.find(one => one.name === name)!

export const completeRounds = group('recordings').runs.filter(run => !run.problem)

/** Only the plain words are needed to describe a saved run. */
export const words = { plain_causes: results.causes, plain_fixes: results.fixes, causes: {}, fixes: {} } as unknown as Choices
