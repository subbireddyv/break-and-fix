import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, NotPossible, type Choices, type Evidence, type Kind, type State, type Wait } from './api'
import { GettingReady } from './GettingReady'
import { Investigate } from './Investigate'
import { MainStory } from './MainStory'
import { ResultView } from './Result'
import { Start } from './Start'

const STAND_IN = 'stand-in'
const GAME = '#game'
const isTest = new URLSearchParams(window.location.search).has('test')

/** Steps of the game in which the visitor has the evidence. */
const WITH_EVIDENCE = ['investigating', 'waiting-for-agent', 'repairing', 'finished']

function useHash(): string {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const update = () => setHash(window.location.hash)
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return hash
}

export function App() {
  const [state, setState] = useState<State | null>(null)
  const [choices, setChoices] = useState<Choices | null>(null)
  const [evidence, setEvidence] = useState<Evidence | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const page = useRef<HTMLDivElement>(null)
  const wantsGame = useHash() === GAME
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

  const needsEvidence = step !== undefined && WITH_EVIDENCE.includes(step)
  useEffect(() => {
    if (needsEvidence && !evidence) api.evidence().then(setEvidence, () => undefined)
    if (!needsEvidence && evidence) setEvidence(null)
  }, [state, needsEvidence, evidence])

  const inMain = step !== undefined && (step.startsWith('main-') || (step === 'start' && !wantsGame))
  // Someone who uses a keyboard or a screen reader is taken to the new step of the game.
  // Waiting for the agent happens on the same screen, and a loading screen comes before the evidence.
  const gameScreen = needsEvidence && !evidence ? 'loading' : step === 'waiting-for-agent' ? 'investigating' : step
  const screen = inMain ? 'main' : gameScreen
  const first = useRef(true)
  useEffect(() => {
    if (screen === undefined) return
    if (!first.current) {
      window.scrollTo(0, 0)
      page.current?.querySelector('h1')?.focus({ preventScroll: true })
    }
    first.current = false
  }, [screen])

  const kind: Kind = inMain ? (isTest ? 'main-test' : 'main') : (isTest ? 'test' : 'visitor')
  // While a round runs, there is nothing else to go to.
  const link = step === 'start'
    ? (wantsGame ? <a href="#">Back to the shop</a> : <GameLink />)
    : step === 'main-finished' ? <GameLink onClick={() => act(api.leave)} />
      : step?.startsWith('main-') ? <button type="button" className="link" onClick={() => act(api.leave)}>{step === 'main-deciding' ? 'End this round' : 'Stop this round'}</button> : null
  const nav = <Nav>{link}</Nav>

  return (
    <div ref={page} className="page">
      {state?.model === STAND_IN && (
        <p className="banner"><b>Stand-in.</b> The agent's answers come from a script, not from an AI model. This round does not count.</p>
      )}
      {(state?.kind ? state.kind.endsWith('test') : isTest) && <p className="banner"><b>Test round.</b> It does not count as a visitor's result.</p>}
      {message && <p className="banner" role="alert">{message}</p>}
      {state?.notice && <p className="banner" role="status">{state.notice}</p>}
      {!state || !choices ? <main className="story green"><div className="sky">{nav}<div className="head"><h1 tabIndex={-1}>Connecting to the store...</h1></div></div></main>
        : inMain ? <main><MainStory state={state as Parameters<typeof MainStory>[0]['state']} {...{ choices, act, kind, nav }} /></main>
          : <main className={`game ${step === 'investigating' || step === 'waiting-for-agent' || (step === 'repairing' && !state.repaired_by) || (step === 'finished' && state.winner !== 'visitor') ? 'yellow' : 'green'}`}>
            {nav}
            <GameStep {...{ state, choices, evidence, act }} onStart={wait => act(() => api.start(kind, wait))}
              onShop={() => { window.location.hash = ''; act(api.leave) }} />
          </main>}
      <footer>
        {step === 'start' && !wantsGame && <GameLink />}
        The orders and customers are made up. The failures are real.
      </footer>
    </div>
  )
}

function Nav({ children }: { children: ReactNode }) {
  return <header className="nav"><b>Break and Fix</b>{children}</header>
}

function GameLink({ onClick }: { onClick?: () => void }) {
  return <a className="game-link" href={GAME} onClick={onClick}>Think you can beat the AI? Try it yourself</a>
}

export type Act = (action: () => Promise<State>) => Promise<void>

interface GameProps {
  state: State
  choices: Choices
  evidence: Evidence | null
  act: Act
  onStart: (wait: Wait) => void
  onShop: () => void
}

function GameStep({ state, choices, evidence, act, onStart, onShop }: GameProps) {
  switch (state.step) {
    case 'start':
      return <Start model={choices.model} normal={state.normal_seconds} needed={state.normal_seconds_needed} onStart={onStart} />
    case 'busy':
      return <div className="hero"><h1 tabIndex={-1}>Someone else is playing</h1><p className="lead">There is only one store, so one round runs at a time. This page changes by itself when the store is free.</p></div>
    case 'getting-ready':
      return <GettingReady secondsLeft={state.seconds_left} onLeave={() => act(api.leave)} />
    case 'investigating':
    case 'waiting-for-agent':
      if (!evidence) return <Loading />
      return <Investigate {...{ choices, evidence, act }} answer={state.step === 'waiting-for-agent' ? state.answer : null}
        secondsLeft={state.step === 'investigating' ? state.seconds_left : null} />
    case 'repairing':
    case 'finished':
      if (!evidence) return <Loading />
      return <ResultView result={state} {...{ choices, evidence, act, onShop }} onAgain={() => onStart('quick')} />
    default:
      return null
  }
}

function Loading() {
  return <div className="hero"><h1 tabIndex={-1}>Loading the evidence...</h1></div>
}
