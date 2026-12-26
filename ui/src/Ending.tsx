import type { Choices, Decision, Ending as EndingState } from './api'
import { CheckList, Reasons } from './Findings'
import { agentProblem } from './format'
import { HistoryChart } from './HistoryChart'
import { plainCause, plainFix } from './plain'

interface Props {
  state: EndingState
  choices: Choices
}

function Side({ state, choices, onAgain }: Props & { onAgain: () => void }) {
  return (
    <section>
      <h2>What was really broken</h2>
      <p className="fix">{plainCause(choices, state.truth.cause, state.truth.service)}</p>
      <button type="button" className="primary big" onClick={onAgain}>Back to the shop</button>
    </section>
  )
}

/** Right and wrong get the same size, so that a mistake is as easy to see as a success. */
function Verdict({ title, right, said, really }: { title: string; right: boolean; said: string; really: string }) {
  return (
    <section className={right ? 'verdict verdict-right' : 'verdict verdict-wrong'}>
      <h2>{title}</h2>
      <p className="verdict-word">{right ? '✓ Right' : '✗ Wrong'}</p>
      <dl>
        <dt>The AI said</dt><dd>{said}</dd>
        {!right && <><dt>Really</dt><dd>{really}</dd></>}
      </dl>
    </section>
  )
}

function decision(state: Decision, choices: Choices): string {
  const suggested = state.agent.answer?.fix
  const tried = state.fixes.map((fix, index) => {
    const worked = fix.fix === state.repaired_by ? 'It helped.' : 'It did not help.'
    return `${index ? 'Then you' : 'You'} approved${fix.fix === suggested ? ' its fix' : ''}: "${plainFix(choices, fix.fix)}" ${worked}`
  })
  return [state.declined && 'You said no to its fix.', ...tried].filter(Boolean).join(' ') || 'You approved no fix.'
}

function Details({ state, choices }: Props) {
  const { agent, truth } = state
  const { answer } = agent
  const answered = answer !== null && answer.cause !== choices.not_sure
  const marks = [
    { at: state.broke_at, label: 'Broken' },
    ...(state.answered_at ? [{ at: state.answered_at, label: answered ? 'AI answered' : 'AI stopped' }] : []),
    ...state.fixes.map(fix => ({ at: fix.approved_at, label: fix.fix === state.repaired_by ? 'Fix that helped' : `Fix ${fix.attempt} did not help` })),
  ]
  return (
    <>
      {answered ? (
        <div className="verdicts">
          <Verdict title="The reason" right={agent.cause_right!} said={plainCause(choices, answer.cause, answer.service)} really={plainCause(choices, truth.cause, truth.service)} />
          <Verdict title="The fix" right={agent.fix_right!} said={plainFix(choices, answer.fix)} really={plainFix(choices, truth.fix)} />
        </div>
      ) : (
        <section className="verdict verdict-open">
          <h2>The AI</h2>
          <p className="verdict-word">? No answer</p>
          <p>{answer ? 'It was not sure, and it said so.' : agentProblem(agent.outcome)} The right fix: {plainFix(choices, truth.fix)}</p>
        </section>
      )}
      <p className="decided">
        {answered && !(agent.cause_right && agent.fix_right) && <b>{!agent.cause_right ? 'It was wrong' : 'Its fix was wrong'}, and it had said that its confidence was {answer.confidence}. </b>}
        {decision(state, choices)}
        {state.ended_by_time_limit && ' The failure ended at its time limit.'}
      </p>
      <HistoryChart history={state.history} marks={marks} />
      <details>
        <summary>The technical details</summary>
        <p>{truth.what_happened}</p>
        <h3>What the AI checked</h3>
        <CheckList steps={state.steps} />
        <Reasons state={state} />
        <p className="quiet">Model: {agent.model ?? 'none'}. Requests to it: {agent.requests ?? 0}.</p>
      </details>
    </>
  )
}

export const Ending = { Side, Details }
