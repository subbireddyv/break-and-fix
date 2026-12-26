import { describe, expect, it } from 'vitest'
import { afterDecision, ending, isDecision, leftOut, moments, nextFrame, pauseBefore, recordedFix, type Moment, type Recording } from './frames'

const at = (now: number, changes: object) => ({ now, order: null, store: null, fixes: [], ...changes }) as unknown as Moment
const deciding = (now: number, fixes: object[] = [], more: object = {}) =>
  at(now, { step: 'main-deciding', fixes, fix_is_running: false, can_try_a_fix: true, repaired_by: null, ...more })
const failed = { fix: 'first', result: 'not-recovered' }
const checking = { fix: 'second', result: 'checking' }

const round: Moment[] = [
  ...Array.from({ length: 75 }, (_, second) => at(second, { step: 'main-waiting' })),
  at(75, { step: 'main-broken' }),
  deciding(76), deciding(77),
  deciding(78, [], { fix_is_running: true }), deciding(79, [{ ...failed, result: 'checking' }]),
  deciding(80, [failed]), deciding(81, [failed]),
  deciding(82, [failed, checking]), deciding(83, [failed, checking], { repaired_by: 'second' }),
  at(84, { step: 'main-finished', fixes: [failed, checking] }),
]

describe('the frames of a recording', () => {
  it('add up to what the page received', () => {
    const all = moments({ frames: [
      { set: { step: 'start', now: 1, order: { sku: 'mouse', own: true } }, drop: [] },
      { set: { now: 2, step: 'main-waiting' }, drop: ['order'] },
    ] } as unknown as Recording)
    expect(all).toEqual([{ step: 'start', now: 1, order: { sku: 'mouse', own: false } }, { step: 'main-waiting', now: 2 }])
  })
})

describe('the replay', () => {
  it('leaves out most of the wait and knows how much', () => {
    const shown = [0]
    while (round[shown.at(-1)!]!.step === 'main-waiting') shown.push(nextFrame(round, shown.at(-1)!))
    expect(shown).toEqual([0, 1, 2, 72, 73, 74, 75])
    expect(leftOut(round, 2, 72)).toBe(69)
    expect(leftOut(round, 0, 1)).toBe(0)
  })

  it('keeps the real time between two frames, and is faster only while the store waits', () => {
    expect(pauseBefore([deciding(1), deciding(3.5)], 0, 1)).toBe(2500)
    expect(pauseBefore([at(1, { step: 'main-broken' }), at(4, { step: 'main-broken' })], 0, 1)).toBe(1000)
    expect(pauseBefore(round, 2, 72)).toBe(1000)
  })

  it('stops once for each decision', () => {
    expect(round.flatMap((_, index) => (isDecision(round, index) ? [index] : []))).toEqual([76, 80])
  })

  it('goes on with the fix that was really approved', () => {
    expect([recordedFix(round, 76), recordedFix(round, 80)]).toEqual(['first', 'second'])
    expect([afterDecision(round, 76), afterDecision(round, 80)]).toEqual([78, 82])
  })

  it('knows when no more fix was approved', () => {
    const stopped = [deciding(1, [failed]), deciding(2, [failed]), at(3, { step: 'main-finished', fixes: [failed] })]
    expect(recordedFix(stopped, 0)).toBeNull()
    expect(afterDecision(stopped, 0)).toBe(2)
  })

  it('stays at the last frame', () => {
    expect(nextFrame(round, round.length - 1)).toBe(round.length - 1)
    expect(ending(round)).toBe(84)
    expect(ending(round.slice(0, 80))).toBe(79)
  })
})
