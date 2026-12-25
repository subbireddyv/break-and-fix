import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type Answer, type Choices, type Evidence } from './api'
import type { Act } from './App'
import { EvidenceView } from './Evidence'
import { causeText, countdown, fixText, serviceText } from './format'
import { Words } from './GettingReady'

interface Props {
  choices: Choices
  evidence: Evidence
  act: Act
  /** Set once the visitor has answered and the agent has not finished yet. */
  answer: Answer | null
  secondsLeft: number | null
}

export function Investigate({ choices, evidence, act, answer, secondsLeft }: Props) {
  return (
    <>
      <div className="complaint">
        <h1 tabIndex={-1}>What broke the store?</h1>
        <blockquote>{choices.complaint}</blockquote>
        <p className="quiet">The agent got the same message, the same lists and a short description of the store.</p>
      </div>
      <div className="columns">
        <div>
          <EvidenceView evidence={evidence} />
          <Words />
        </div>
        <aside className="panel" id="answer" aria-label="Your answer">
          {answer ? <Waiting choices={choices} answer={answer} /> : <AnswerForm choices={choices} act={act} secondsLeft={secondsLeft!} />}
        </aside>
      </div>
      {!answer && <a className="jump" href="#answer">Give your answer <span>{countdown(secondsLeft!)}</span></a>}
    </>
  )
}

function Waiting({ choices, answer }: { choices: Choices; answer: Answer }) {
  const heading = useRef<HTMLHeadingElement>(null)
  // The button that was used is gone, so the focus needs a new place.
  useEffect(() => heading.current?.focus(), [])
  return (
    <div role="status">
      <h2 ref={heading} tabIndex={-1}>Your answer is saved</h2>
      <p>{causeText(choices, answer.cause)}</p>
      <p>Service: {serviceText(choices, answer.service)}</p>
      <p>Fix: {fixText(choices, answer.fix)}</p>
      <p><b>The agent is still working.</b> The comparison appears as soon as it is done, at the latest in two minutes.</p>
    </div>
  )
}

function AnswerForm({ choices, act, secondsLeft }: { choices: Choices; act: Act; secondsLeft: number }) {
  const [cause, setCause] = useState('')
  const [service, setService] = useState('')
  const [fix, setFix] = useState('')
  const [sending, setSending] = useState(false)
  const [leaving, setLeaving] = useState(false)
  // Without a known problem there is no service and nothing to fix, for the agent as well.
  const nothingToFix = cause === choices.not_sure || cause === choices.no_problem
  const complete = cause && (nothingToFix || (service && fix))

  async function send(event: FormEvent) {
    event.preventDefault()
    setSending(true)
    await act(() => api.answer({ cause, service: nothingToFix ? choices.not_sure : service, fix: nothingToFix ? choices.no_fix : fix }))
    setSending(false)
  }

  return (
    <form onSubmit={send}>
      <h2>Your answer</h2>
      <p className="timer"><span role="timer">{countdown(secondsLeft)}</span> {secondsLeft > 0 ? 'left to answer' : 'Time is up. You can still answer, but there may be no time left to repair the store.'}</p>
      <label>What is the cause?
        <select value={cause} onChange={event => setCause(event.target.value)} required>
          <option value="" disabled>Choose a cause</option>
          {Object.entries(choices.causes).map(([name, text]) => <option key={name} value={name}>{text}</option>)}
          <option value={choices.not_sure}>Not sure</option>
        </select>
      </label>
      {!nothingToFix && (
        <>
          <label>Which service has the problem?
            <select value={service} onChange={event => setService(event.target.value)} required>
              <option value="" disabled>Choose a service</option>
              {choices.services.map(name => <option key={name} value={name}>{serviceText(choices, name)}</option>)}
            </select>
          </label>
          <label>Which fix would you try first?
            <select value={fix} onChange={event => setFix(event.target.value)} required>
              <option value="" disabled>Choose a fix</option>
              {Object.entries(choices.fixes).map(([name, text]) => <option key={name} value={name}>{text}</option>)}
              <option value={choices.no_fix}>No fix</option>
            </select>
          </label>
        </>
      )}
      {cause && <p className="chosen">{[causeText(choices, cause), !nothingToFix && service && `Service: ${serviceText(choices, service)}`, !nothingToFix && fix && `Fix: ${fixText(choices, fix)}`].filter(Boolean).join('. ')}.</p>}
      <button type="submit" className="primary" disabled={!complete || sending}>Give this answer</button>
      <p className="quiet">You cannot change it afterwards. Some causes and fixes on the lists have nothing to do with this round.</p>
      {leaving ? (
        <p>End this round? <button type="button" onClick={() => act(api.leave)}>End it</button> <button type="button" onClick={() => setLeaving(false)}>Go on</button></p>
      ) : <button type="button" className="link" onClick={() => setLeaving(true)}>Stop this round</button>}
    </form>
  )
}
