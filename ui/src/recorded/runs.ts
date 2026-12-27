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

/** The agent and the program with fixed rules on the same runs. */
export interface SideBySide { agent: Totals; rules: Totals }

export interface LockedRun extends Run {
  number: number
  /** Whether the agent read data in which the cause can be seen. Null on a store without a failure. */
  opened_the_cause: boolean | null
  checks: number
  repeats: number
  rules: Pick<Run, 'cause' | 'service' | 'fix' | 'confidence' | 'cause_right' | 'fix_right'>
}

export interface LockedTest {
  failures: SideBySide
  healthy: SideBySide
  by_failure: (SideBySide & { truth: NonNullable<Run['truth']> })[]
  misses: { runs: number; never_opened: number; checks: number; repeats: number }
  runs: LockedRun[]
}

export const results = saved as unknown as { locked: LockedTest; groups: Group[]; version_2: Totals; total: Totals; causes: Record<string, string>; fixes: Record<string, string> }

export const group = (name: string) => results.groups.find(one => one.name === name)!

export const completeRounds = group('recordings').runs.filter(run => !run.problem)

/** Only the plain words are needed to describe a saved run. */
export const words = { plain_causes: results.causes, plain_fixes: results.fixes, causes: {}, fixes: {} } as unknown as Choices
