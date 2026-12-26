import { describe, expect, it } from 'vitest'
import type { AgentStep, Choices, Ending, FollowedOrder, MainState } from './api'
import { finding, toMetric } from './plain'
import { END, busiestStop, destination, places, pointAt, queueSpot } from './route'
import { describe as describeStore } from './Scene'
import { headline } from './story'

const choices = { fixes: { good: 'Good', bad: 'Bad', other: 'Other' }, causes: { x: 'X' }, plain_causes: {}, plain_fixes: {}, not_sure: 'not-sure' } as unknown as Choices
const order = (changes: Partial<FollowedOrder> = {}): FollowedOrder =>
  ({ id: '1', sku: 'mouse', status: 'PENDING', stop: 'payments', placed_at: 70, own: true, ahead: 0, seen: {}, ...changes })
const base = { now: 100, store: null, wait: 'quick' as const }
const step = (changes: Partial<AgentStep>): AgentStep => ({ id: 'r1', tool: 'read_metric', arguments: { name: 'kafka_messages_waiting' }, worked: true, ...changes })

describe('the followed order', () => {
  const broken = (one: FollowedOrder | null) => headline({ ...base, step: 'main-broken', seconds_left: 10, follows: false, order: one }, choices, true)

  it('is only called confirmed when the store says so', () => {
    const bought = (status: string) => headline({ ...base, step: 'start', normal_seconds: 0, normal_seconds_needed: { quick: 75, full: 240 }, order: order({ status, seen: { finished: 0.36 } }) }, choices, true)
    expect(bought('PENDING').title).toBe('Your mouse is on its way.')
    expect(bought('CONFIRMED').title).toBe('Your mouse is confirmed.')
    expect(bought('CONFIRMED').lead).toContain('0.4 seconds')
    expect(bought('CONFIRMED').lead).toContain('slower')
  })

  it('is stuck after a while, and says when it belongs to someone else', () => {
    expect(broken(order()).title).toBe('Your mouse is stuck.')
    expect(broken(order({ placed_at: 93 })).title).toBe('Your mouse is waiting.')
    expect(broken(order({ own: false })).title).toBe('This mouse is stuck.')
    expect(broken(order({ own: false })).lead).toContain('You bought nothing')
    expect(broken(order({ status: 'CONFIRMED', seen: { finished: 21 } })).title).toBe('Your mouse took 21 seconds.')
    expect(broken(null).title).toBe('The store is broken.')
  })
})

describe('the ending', () => {
  const finished = (changes: Partial<Ending>, agent: Partial<Ending['agent']> = {}, recorded = false) => headline({
    ...base, step: 'main-finished', order: order({ own: !recorded, status: 'CONFIRMED', seen: { finished: 90 } }), steps: [], declined: false, fixes: [], fix_is_running: false,
    can_try_a_fix: false, max_fixes: 3, repaired_by: null, seconds_left: 0, broke_at: 0, finished_at: 100, answered_at: 0, ended_by_time_limit: false, history: [],
    truth: { cause: 'x', service: 'orders', fix: 'good', what_happened: '' }, ...changes,
    agent: { answer: { cause: 'x', service: 'orders', fix: 'good', confidence: 'high', explanation: '', evidence: [] }, outcome: 'answered', seconds: 9, requests: 2, model: 'm', removed_evidence: 0, cause_right: true, fix_right: true, ...agent },
  } as MainState, choices, true, recorded)
  const tried = (...fixes: string[]) => fixes.map(fix => ({ fix })) as Ending['fixes']
  const wrong = { answer: { cause: 'y', service: 'orders', fix: 'bad', confidence: 'high', explanation: '', evidence: [] }, cause_right: false, fix_right: false }
  const notSure = { answer: { ...wrong.answer, cause: 'not-sure', fix: 'none' }, cause_right: false, fix_right: false }

  const cases = [
    ['Fixed. The AI was right.', { repaired_by: 'good', fixes: tried('good') }, {}],
    ['Fixed. The AI was wrong.', { repaired_by: 'good', fixes: tried('bad', 'good') }, wrong],
    ['Fixed, but not by the AI.', { repaired_by: 'good', fixes: tried('bad', 'good') }, { ...wrong, cause_right: true }],
    ['Fixed, but the AI gave the wrong reason.', { repaired_by: 'good', fixes: tried('good') }, { cause_right: false }],
    ['The fix failed. The AI was wrong.', { fixes: tried('bad') }, wrong],
    ['The fix failed. The AI was half right.', { fixes: tried('bad') }, { ...wrong, cause_right: true }],
    ['You said no. The AI was half right.', { declined: true }, { ...wrong, cause_right: true }],
    ['You said no. The AI was right.', { declined: true }, {}],
    ['You said no. The AI was wrong.', { declined: true }, wrong],
    ['The AI was not sure.', {}, notSure],
    ['You fixed it. The AI was not sure.', { repaired_by: 'good', fixes: tried('good') }, notSure],
    ['The AI had reached its free limit.', {}, { answer: null, outcome: 'quota-reached' }],
    ['The AI gave no answer.', {}, { answer: null, outcome: 'time-limit' }],
    ['Time ran out.', { ended_by_time_limit: true }, {}],
  ] as [string, Partial<Ending>, Partial<Ending['agent']>][]

  it.each(cases)('%s', (title, changes, agent) => {
    const shown = finished(changes, agent)
    expect(shown.title).toBe(title)
    expect(shown.tone).toBe(changes.repaired_by ? 'green' : 'yellow')
    expect(shown.lead).toContain('Your mouse is confirmed')
  })

  it('never says that the visitor did what a script did in a recording', () => {
    const texts = cases.filter(([, changes]) => !changes.declined).map(([, changes, agent]) => finished(changes, agent, true)).map(({ title, lead }) => `${title} ${lead}`)
    expect(texts.filter(text => /\byou(r)?\b/i.test(text))).toEqual([])
    expect(texts.join(' ')).toContain('A script then ran the right fix.')
  })

  it('says that the reset finished an order only when that is true', () => {
    // The order was placed at second 70 and finished at second 160.
    expect(finished({ finished_at: 100 }).lead).toContain('the page put the store back')
    expect(finished({ finished_at: 170 }).lead).not.toContain('the page put the store back')
  })
})

describe('a check of the agent', () => {
  it('says what the numbers did', () => {
    const series = { orders: [['23:59:50', 0], ['00:00:00', 0]], payments: [['23:59:50', 0], ['00:00:00', 0], ['00:00:10', 0], ['00:00:20', 40]] } as AgentStep['series']
    expect(finding(step({ series }))).toMatchObject({ result: '40 waiting at Payments', changed: true })
    expect(finding(step({ series: { orders: [['10:00:00', 5], ['10:00:10', 6]] } })).result).toBe('no big change')
    expect(finding(step({ tool: 'search_logs', arguments: { service: 'payments' }, lines: 14 })).result).toBe('14 notes')
  })

  it('becomes a chart with its gaps', () => {
    const metric = toMetric(step({ series: { orders: [['10:00:00', 1], ['10:00:20', 3]] } }))
    expect(metric).toMatchObject({ start: 36000, step: 10, series: { orders: [1, null, 3] } })
  })

  it('may run over midnight', () => {
    const metric = toMetric(step({ series: { orders: [['23:59:50', 1], ['00:00:00', 2]] } }))
    expect(metric).toMatchObject({ start: 86390, series: { orders: [1, 2] } })
  })
})

describe('the model store', () => {
  it('moves parcels from the shop to the finished orders', () => {
    expect(pointAt(0)).toEqual([1.5, 2.45])
    expect(pointAt(END + 5).map(value => value.toFixed(2))).toEqual(['1.60', '8.05'])
    expect(destination('confirmed', 0)).toBe(END)
    expect(destination('inventory', 0)).toBeLessThan(destination('payments', 0))
  })

  it('has a limited number of places but says the real count', () => {
    expect(queueSpot('payments', 500)).toEqual(queueSpot('payments', places('payments') - 1))
    expect(queueSpot('payments', 500).at).toBeGreaterThan(destination('inventory', 0))
    expect(describeStore({ orders: 0, inventory: 0, payments: 500 }, null)).toContain('500 orders wait at Payments')
  })

  it('does not call one or two orders a queue', () => {
    expect(busiestStop({ orders: 0, inventory: 2, payments: 1 })).toBeNull()
    expect(busiestStop({ orders: 0, inventory: 3, payments: 9 })).toBe('payments')
  })
})
