import type { Choices, MainState, StartState } from '../api'
import { isChecking } from '../story'

/** What the page received in a real round, one frame for each second. Written by evals/record.py. */
export interface Recording {
  number: number
  recorded_at: string
  model: string | null
  /** Why the round broke off, if it did. */
  problem: string | null
  choices: Choices | null
  frames: { set: Record<string, unknown>; drop: string[] }[]
}

export type Moment = StartState | MainState
type Deciding = Extract<MainState, { step: 'main-deciding' }>

/** Every frame holds only what changed, so each one is added to the one before. */
export function moments({ frames }: Recording): Moment[] {
  let state: Record<string, unknown> = {}
  return frames.map(({ set, drop }) => {
    state = { ...state, ...set }
    for (const name of drop) delete state[name]
    return nobodysOrder(state as unknown as Moment)
  })
}

/** A script bought this order. The visitor of the replay did not, so the page may not call it theirs. */
function nobodysOrder(state: Moment): Moment {
  return state.order ? { ...state, order: { ...state.order, own: false } } : state
}

const SECONDS_SHOWN_OF_THE_WAIT = 3

const isOpen = (state: Moment): state is Deciding => state.step === 'main-deciding' && !isChecking(state) && !state.repaired_by

/** Frames in which somebody has to decide. The replay stops at the first of each group. */
export function isDecision(all: Moment[], index: number): boolean {
  const [before, now] = [all[index - 1], all[index]!]
  return isOpen(now) && (now.can_try_a_fix || !now.fixes.length) && !(before && isOpen(before) && before.fixes.length === now.fixes.length)
}

/** The frame after this one. Most of the normal time before the failure is left out, and the page says so. */
export function nextFrame(all: Moment[], index: number): number {
  const now = all[index]
  if (now?.step === 'main-waiting') {
    const first = all.findIndex(state => state.step === 'main-waiting')
    const end = all.findIndex((state, at) => at > first && state.step !== 'main-waiting')
    if (index - first === SECONDS_SHOWN_OF_THE_WAIT - 1 && end - SECONDS_SHOWN_OF_THE_WAIT > index) return end - SECONDS_SHOWN_OF_THE_WAIT
  }
  return Math.min(index + 1, all.length - 1)
}

/** A gap of a few seconds is only a slow request. */
export const SECONDS_WORTH_A_NOTE = 10

/** Seconds of the round that are left out when the replay goes from one frame to the other. */
export const leftOut = (all: Moment[], from: number, to: number) => Math.max(0, Math.round(all[to]!.now - all[from]!.now) - 1)

/** Real time while something can be seen or read, faster while the store only waits. */
export function speed(state: Moment): number {
  return state.step === 'main-broken' || (state.step === 'main-deciding' && isChecking(state)) ? 3 : 1
}

/** Milliseconds until the next frame. The real distance counts, because a request in a round can take a little longer. */
export function pauseBefore(all: Moment[], from: number, to: number): number {
  const seconds = leftOut(all, from, to) > SECONDS_WORTH_A_NOTE ? 1 : all[to]!.now - all[from]!.now
  return (seconds * 1000) / speed(all[from]!)
}

/** The fix that was approved next in the recording, or null if no more fix was. */
export function recordedFix(all: Moment[], index: number): string | null {
  const tried = fixesOf(all[index]!).length
  const later = all.slice(index).find(state => fixesOf(state).length > tried)
  return later ? fixesOf(later)[tried]!.fix : null
}

/** Where the replay goes on after the decision that was recorded. */
export function afterDecision(all: Moment[], index: number): number {
  const tried = fixesOf(all[index]!).length
  const next = all.findIndex((state, at) => at > index && (state.step !== 'main-deciding' || state.fix_is_running || state.fixes.length > tried))
  return next < 0 ? all.length - 1 : next
}

export function ending(all: Moment[]): number {
  const index = all.findIndex(state => state.step === 'main-finished')
  return index < 0 ? all.length - 1 : index
}

const fixesOf = (state: Moment) => ('fixes' in state ? state.fixes : [])

/** 1 January 2026 */
export const day = (time: string) => new Date(time).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
