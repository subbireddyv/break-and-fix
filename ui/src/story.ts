import type { Choices, FollowedOrder, MainState, StartState } from './api'
import { plainCause, stopName } from './plain'
import { agentProblem, countdown, seconds } from './format'

export type Tone = 'green' | 'yellow'

export interface Headline {
  tone: Tone
  title: string
  lead: string
}

/** Until then an order may just be on its way. */
const SECONDS_UNTIL_IT_WAITS = 5
const SECONDS_UNTIL_IT_IS_STUCK = 12
const NORMAL_SECONDS = 2

export const orderName = (order: FollowedOrder) => `${order.own ? 'Your' : 'This'} ${order.sku}`

function orderHeadline(order: FollowedOrder | null, now: number, recorded: boolean): [string, string] {
  if (!order) return ['The store is broken.', '']
  const name = orderName(order)
  const whose = order.own || recorded ? '' : 'You bought nothing, so the page follows the real order of someone else. '
  if (order.status === 'CONFIRMED') {
    const took = order.seen.finished ?? 0
    return took > NORMAL_SECONDS
      ? [`${name} took ${seconds(took)}.`, `${whose}Normally an order takes less than a second.`]
      : [`${name} got through.`, `${whose}It took ${shortSeconds(took)}. Look at the store for orders that wait.`]
  }
  if (order.status !== 'PENDING') return [`${name} was sent back.`, whose]
  const waited = now - order.placed_at
  if (waited < SECONDS_UNTIL_IT_WAITS) return [`${name} is on its way.`, whose]
  return [
    `${name} is ${waited < SECONDS_UNTIL_IT_IS_STUCK ? 'waiting' : 'stuck'}.`,
    `${whose}It has waited for ${seconds(waited)} and is now at ${stopName(order.stop)}.`,
  ]
}

export function shortSeconds(value: number): string {
  return `${value.toFixed(value < 10 ? 1 : 0)} seconds`
}

/**
 * The big headline of the main story. Before the end it uses only the store's own data and the answer of the agent.
 * In a recorded round a script bought and approved, so nothing may sound as if the visitor had done it.
 */
export function headline(state: StartState | MainState, choices: Choices, stepsShown: boolean, recorded = false): Headline {
  const { order, now } = state
  switch (state.step) {
    case 'start':
      if (!order) return recorded ? { tone: 'green', title: 'The store runs normally.', lead: 'A script buys something, like a customer would.' } : {
        tone: 'green', title: 'Buy something. Then break the store.',
        lead: 'This small store really runs on this computer. When it breaks, an AI looks for the reason, and you decide about its fix.',
      }
      if (order.status !== 'CONFIRMED') return { tone: 'green', title: `${orderName(order)} is on its way.`, lead: 'It goes through Orders, Inventory and Payments.' }
      return {
        tone: 'green', title: `${orderName(order)} is confirmed.`,
        lead: `It really went through all three stops, in ${shortSeconds(order.seen.finished ?? 0)}. The picture shows it slower, so that you can follow it.`,
      }
    case 'main-waiting':
      return {
        tone: 'green', title: state.seconds_left > 0 ? `The store breaks in ${countdown(state.seconds_left)}.` : 'The store breaks now.',
        lead: `First it has to run normally for ${state.wait === 'quick' ? '75 seconds' : '4 minutes'}. The AI compares that time with what comes after, and nothing older may be in its data.`,
      }
    case 'main-broken': {
      const [title, lead] = orderHeadline(order, now, recorded)
      const next = state.seconds_left > 0 ? `The AI starts in ${countdown(state.seconds_left)}, when there is enough to see.` : 'The AI starts now.'
      return { tone: 'yellow', title, lead: `${lead || 'Something real just broke. Nobody says what.'} ${next}` }
    }
    case 'main-investigating':
      return investigating(order, now, recorded)
    case 'main-deciding':
      return stepsShown ? deciding(state, choices, recorded) : investigating(order, now, recorded)
    case 'main-finished':
      return ending(state, choices, recorded)
  }
}

function investigating(order: FollowedOrder | null, now: number, recorded: boolean): Headline {
  const [title, lead] = orderHeadline(order, now, recorded)
  return { tone: 'yellow', title, lead: `${lead} An AI is looking for the reason. It can look, but it cannot change anything.`.trim() }
}

type Deciding = Extract<MainState, { step: 'main-deciding' }>
type Finished = Extract<MainState, { step: 'main-finished' }>

export const isChecking = (state: Deciding) => state.fix_is_running || state.fixes.at(-1)?.result === 'checking'
export const suggests = (choices: Choices, state: Deciding | Finished) => state.agent.answer !== null && state.agent.answer.fix in choices.fixes

function deciding(state: Deciding, choices: Choices, recorded: boolean): Headline {
  const { answer, outcome } = state.agent
  if (state.repaired_by) return { tone: 'green', title: 'Orders move again.', lead: 'The fix helped. The last step of the order is still missing.' }
  if (isChecking(state)) return { tone: 'yellow', title: 'The fix ran.', lead: 'Now the page checks whether orders really move again. This takes up to 30 seconds.' }
  if (state.fixes.length) return {
    tone: 'yellow', title: 'That fix did not help.',
    lead: `Orders still do not move normally${state.can_try_a_fix ? '.' : ', and no more fixes can be tried.'}${state.can_try_a_fix && !recorded ? ' You can try another fix.' : ''}`,
  }
  if (state.declined) return { tone: 'yellow', title: 'You said no.', lead: 'Nothing was changed, so the store is still broken.' }
  const byYourself = recorded ? '' : ' You can still try a fix yourself.'
  if (!answer) return { tone: 'yellow', title: outcome === 'quota-reached' ? 'The AI has reached its free limit.' : 'The AI gave no answer.', lead: `${agentProblem(outcome)}${byYourself}` }
  if (answer.cause === choices.not_sure) return { tone: 'yellow', title: 'The AI is not sure.', lead: `It found no clear reason, so it suggests nothing.${byYourself}` }
  const says = `It says: "${plainCause(choices, answer.cause, answer.service)}" It says its confidence is ${answer.confidence}.`
  if (!suggests(choices, state)) return { tone: 'yellow', title: 'The AI suggests no fix.', lead: says }
  return { tone: 'yellow', title: 'The AI suggests a fix.', lead: `${says} It can be wrong.` }
}

function lastOrder({ order, finished_at }: Finished): string {
  if (!order) return ''
  if (order.status === 'CONFIRMED') {
    const took = order.seen.finished ?? 0
    // The page repairs the store after the round. An order that finished before got through without that.
    return `${orderName(order)} is confirmed after ${seconds(took)}.${order.placed_at + took > finished_at ? ' That is because the page put the store back in order.' : ''}`
  }
  if (order.status !== 'PENDING') return `${orderName(order)} was sent back.`
  return `${orderName(order)} is still waiting. The page is putting the store back in order.`
}

function ending(state: Finished, choices: Choices, recorded: boolean): Headline {
  const { answer, outcome, cause_right, fix_right } = state.agent
  const tone = state.repaired_by ? 'green' : 'yellow'
  const order = lastOrder(state)
  const say = (title: string, lead = '') => ({ tone, title, lead: [lead, order].filter(Boolean).join(' ') }) as const
  const right = cause_right && fix_right
  const verdict = right ? 'The AI was right.' : cause_right || fix_right ? 'The AI was half right.' : 'The AI was wrong.'
  const half = right || !(cause_right || fix_right) ? '' : cause_right ? 'It found the reason, but its fix was wrong.' : 'Its fix was right, but it gave the wrong reason.'

  const notSure = answer?.cause === choices.not_sure
  if (!answer || notSure) {
    const reason = notSure ? 'The AI was not sure.' : outcome === 'quota-reached' ? 'The AI had reached its free limit.' : 'The AI gave no answer.'
    if (state.repaired_by) return recorded ? say(reason, 'A script then ran the right fix.') : say(`You fixed it. ${reason}`)
    if (state.fixes.length) return recorded ? say(reason, 'The fix that a script chose failed.') : say('Your fix failed.', reason)
    return say(reason, 'The store was not fixed in this round.')
  }
  if (state.repaired_by) {
    if (state.repaired_by === answer.fix) return right ? say('Fixed. The AI was right.') : say('Fixed, but the AI gave the wrong reason.')
    const better = recorded ? 'A script then ran the right fix.' : 'You chose a better fix.'
    return cause_right ? say('Fixed, but not by the AI.', `${half} ${better}`) : say('Fixed. The AI was wrong.', better)
  }
  if (state.fixes.length) return say(`The fix failed. ${verdict}`, [!recorded && state.fixes[0]!.fix !== answer.fix && 'You did not use the fix of the AI.', half].filter(Boolean).join(' '))
  if (state.ended_by_time_limit) return say('Time ran out.', `Nobody approved a fix. ${half || verdict}`)
  if (state.declined) return say(`You said no. ${verdict}`, fix_right ? `${half} Its fix would have worked.`.trim() : `${half} That fix would not have helped.`.trim())
  return say(verdict, `${half} No fix was approved.`.trim())
}
