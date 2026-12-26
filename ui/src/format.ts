import type { Choices, Winner } from './api'

/** Hours, minutes and seconds in UTC, because the agent quotes times in UTC. */
export function clock(milliseconds: number, withMilliseconds = false): string {
  return new Date(milliseconds).toISOString().slice(11, withMilliseconds ? 23 : 19)
}

export function countdown(seconds: number): string {
  const whole = Math.max(0, Math.ceil(seconds))
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

export function duration(milliseconds: number): string {
  if (milliseconds >= 1000) return `${(milliseconds / 1000).toFixed(1)} s`
  return milliseconds >= 10 ? `${Math.round(milliseconds)} ms` : `${milliseconds.toFixed(1)} ms`
}

export function seconds(value: number | null): string {
  if (value === null) return 'no time'
  if (Math.round(value) === 1) return '1 second'
  return value < 60 ? `${Math.round(value)} seconds` : `${countdown(value)} minutes`
}

export function amount(value: number | null | undefined): string {
  if (value === null || value === undefined) return 'none'
  if (value === 0) return '0'
  return Math.abs(value) >= 100 ? value.toFixed(0) : String(Number(value.toPrecision(3)))
}

export function causeText(choices: Choices, cause: string): string {
  return choices.causes[cause] ?? 'Not sure'
}

export function serviceText(choices: Choices, service: string): string {
  if (service === choices.not_sure) return 'Not sure'
  return service === choices.no_service ? 'No service' : service
}

export function fixText(choices: Choices, fix: string): string {
  return choices.fixes[fix] ?? 'No fix'
}

const WINNERS: Record<Winner, string> = {
  visitor: 'You win',
  agent: 'The agent wins',
  tie: 'It is a tie',
  nobody: 'Nobody wins',
  'no-contest': 'No contest',
}

export function winnerText(winner: Winner): string {
  return WINNERS[winner]
}

interface Scores {
  cause_right: boolean
  fix_right: boolean | null
}

export function winnerReason(winner: Winner, visitor: Scores, agent: Scores): string {
  if (winner === 'nobody') return 'Neither you nor the agent found the right cause and service.'
  if (winner === 'no-contest') return 'The agent could not play this round, so there is nothing to compare.'
  if (winner === 'tie') return 'Same result in the same time.'
  if (visitor.cause_right !== agent.cause_right) return 'Decided by the right cause and service.'
  if (visitor.fix_right !== agent.fix_right) return 'Both found the cause. Decided by the right fix.'
  return 'Same cause and same result for the fix. Decided by speed.'
}

const AGENT_PROBLEMS: Record<string, string> = {
  'quota-reached': 'The free limit of the AI model is used up for now, so the agent could not answer.',
  'model-failed': 'The AI model could not be reached, so the agent could not answer.',
  'internal-error': 'The agent had a technical problem and could not answer.',
  'time-limit': 'The agent ran out of time and gave no answer.',
  'request-limit': 'The agent used up its requests and gave no answer.',
}

export function agentProblem(outcome: string | null): string {
  return AGENT_PROBLEMS[outcome ?? 'internal-error'] ?? 'The agent gave no answer.'
}
