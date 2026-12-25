import { useCallback, useEffect, useRef, useState } from 'react'
import { api, NotPossible, type Choices, type Evidence, type State } from './api'
import { GettingReady } from './GettingReady'
import { Investigate } from './Investigate'
import { ResultView } from './Result'
import { Start } from './Start'

const STEPS = ['Start', 'Getting ready', 'Investigate', 'Compare and repair', 'Result']
const STEP_NUMBER: Record<State['step'], number> = {
  start: 0, busy: 0, 'getting-ready': 1, investigating: 2, 'waiting-for-agent': 2, repairing: 3, finished: 4,
}
const STAND_IN = 'stand-in'
const isTest = new URLSearchParams(window.location.search).has('test')

export function App() {
  const [state, setState] = useState<State | null>(null)
  const [choices, setChoices] = useState<Choices | null>(null)
  const [evidence, setEvidence] = useState<Evidence | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const main = useRef<HTMLElement>(null)
  const step = state?.step

  const act = useCallback(async (action: () => Promise<State>) => {
    try {
      setState(await action())
      setMessage(null)
    } catch (error) {
      setMessage(error instanceof NotPossible ? 'That is not possible at this moment.' : 'The connection is lost. Trying again.')
    }
  }, [])

  useEffect(() => {
    let timer: number
    let stopped = false
    async function poll() {
      await act(api.state)
      if (!stopped) timer = window.setTimeout(poll, 1000)
    }
    poll()
    return () => { stopped = true; window.clearTimeout(timer) }
  }, [act])

  useEffect(() => {
    if (state?.ready && !choices) api.choices().then(setChoices, () => undefined)
  }, [state, choices])

  const needsEvidence = step !== undefined && STEP_NUMBER[step] >= 2
  useEffect(() => {
    if (needsEvidence && !evidence) api.evidence().then(setEvidence, () => undefined)
    if (!needsEvidence && evidence) setEvidence(null)
  }, [state, needsEvidence, evidence])

  // Someone who uses a keyboard or a screen reader is taken to the new step.
  // Waiting for the agent happens on the same screen, and a loading screen comes before the evidence.
  const screen = needsEvidence && !evidence ? 'loading' : step === 'waiting-for-agent' ? 'investigating' : step
  const first = useRef(true)
  useEffect(() => {
    if (screen === undefined) return
    if (!first.current) {
      window.scrollTo(0, 0)
      main.current?.querySelector('h1')?.focus({ preventScroll: true })
    }
    first.current = false
  }, [screen])

  return (
    <>
      <header className="top">
        <span className="brand"><img src="/icon.svg" alt="" width="28" height="28" /> Break and Fix</span>
        {step && (
          <ol className="progress" aria-label="Steps of a round">
            {STEPS.map((name, index) => (
              <li key={name} aria-current={index === STEP_NUMBER[step] ? 'step' : undefined}
                className={index < STEP_NUMBER[step] ? 'done' : undefined}>
                <span className="number">{index < STEP_NUMBER[step] ? '✓' : index + 1}</span> <span className="step-label">{name}</span>
              </li>
            ))}
          </ol>
        )}
      </header>
      {state?.model === STAND_IN && (
        <p className="banner banner-strong"><b>Stand-in.</b> The agent's answers come from a script, not from an AI model. This round does not count.</p>
      )}
      {(state?.kind ?? (isTest ? 'test' : 'visitor')) === 'test' && (
        <p className="banner"><b>Test round.</b> It does not count as a visitor's result.</p>
      )}
      {message && <p className="banner banner-strong" role="alert">{message}</p>}
      {state?.notice && <p className="banner" role="status">{state.notice}</p>}
      <main ref={main}>
        {!state || !choices ? <p>Connecting to the store...</p> : <Step {...{ state, choices, evidence, act }} />}
      </main>
      <footer>
        A portfolio project. The store, its orders and its customers are made up. The failures are real ones, in a store that runs on this computer.
        {' '}Only the results of a round are saved, and nothing about you.
      </footer>
    </>
  )
}

export type Act = (action: () => Promise<State>) => Promise<void>

interface StepProps {
  state: State
  choices: Choices
  evidence: Evidence | null
  act: Act
}

function Step({ state, choices, evidence, act }: StepProps) {
  switch (state.step) {
    case 'start':
      return <Start model={choices.model} normal={state.normal_seconds} needed={state.normal_seconds_needed}
        onStart={() => act(() => api.start(isTest ? 'test' : 'visitor'))} />
    case 'busy':
      return <><h1 tabIndex={-1}>Someone else is playing</h1><p>There is only one store, so one round runs at a time. This page changes by itself when the store is free.</p></>
    case 'getting-ready':
      return <GettingReady secondsLeft={state.seconds_left} onLeave={() => act(api.leave)} />
    case 'investigating':
    case 'waiting-for-agent':
      if (!evidence) return <h1 tabIndex={-1}>Loading the evidence...</h1>
      return <Investigate {...{ choices, evidence, act }} answer={state.step === 'waiting-for-agent' ? state.answer : null}
        secondsLeft={state.step === 'investigating' ? state.seconds_left : null} />
    default:
      if (!evidence) return <h1 tabIndex={-1}>Loading the evidence...</h1>
      return <ResultView result={state} {...{ choices, evidence, act }} onAgain={() => act(() => api.start(isTest ? 'test' : 'visitor'))} />
  }
}
