import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api, type AgentStep, type Choices, type Kind, type MainState, type Sku, type StartState, type Wait } from './api'
import type { Act } from './App'
import { Board } from './Board'
import { Ending } from './Ending'
import { CheckList, Reasons } from './Findings'
import { countdown } from './format'
import { plainFix } from './plain'
import { Products } from './Products'
import { Scene } from './Scene'
import { headline, isChecking, suggests } from './story'
import { useMedia } from './useMedia'
import { useShownSteps } from './useShownSteps'
import { WaitChoice } from './WaitChoice'

const SECONDS_FROM_BREAK_TO_AGENT = 45

interface Props {
  state: StartState | MainState
  choices: Choices
  act: Act
  kind: Kind
  nav: ReactNode
}

export function MainStory({ state, choices, act, kind, nav }: Props) {
  const still = useMedia('(prefers-reduced-motion: reduce)')
  const steps = 'steps' in state ? state.steps : []
  const shown = useShownSteps(steps.length, state.step === 'main-broken' || state.step === 'main-investigating', still)
  const investigating = state.step === 'main-investigating' || (state.step === 'main-deciding' && shown < steps.length)
  const { tone, title, lead } = headline(state, choices, shown >= steps.length)
  const heading = useRef<HTMLHeadingElement>(null)
  // The words change with every second. Only a new kind of headline is worth an announcement.
  const screen = investigating ? 'main-investigating' : state.step === 'main-deciding'
    ? `${state.step}-${state.fixes.length}-${state.declined}-${isChecking(state)}-${state.repaired_by}` : state.step
  const first = useRef(true)
  useEffect(() => {
    if (!first.current) {
      window.scrollTo(0, 0)
      heading.current?.focus({ preventScroll: true })
    }
    first.current = false
  }, [screen])
  // A button that was used is gone, so the focus needs a new place.
  const order = state.order?.id
  useEffect(() => { if (document.activeElement === document.body && order) heading.current?.focus({ preventScroll: true }) }, [order])

  const showBoard = state.store && (state.step === 'start' ? state.order : investigating || state.step === 'main-broken')
  return (
    <div className={`story ${tone}`}>
      <div className="sky">
        {nav}
        <div className="head">
          <h1 ref={heading} tabIndex={-1}>{title}</h1>
          <p>{lead}</p>
        </div>
      </div>
      <div className="stage"><Scene store={state.store} order={state.order} now={state.now} /></div>
      <div className="below">
        <div className="side">
          {state.step === 'start' && <Shop state={state} act={act} kind={kind} />}
          {state.step === 'main-waiting' && <WhatComes wait={state.wait} />}
          {state.step === 'main-broken' && <BuyAgain state={state} act={act} />}
          {investigating && <Checks steps={steps.slice(0, shown)} />}
          {!investigating && state.step === 'main-deciding' && <Decide {...{ state, choices, act }} />}
          {state.step === 'main-finished' && <Ending.Side state={state} choices={choices} onAgain={() => act(api.leave)} />}
        </div>
        {!investigating && state.step === 'main-deciding' && state.fixes.length === 0 && !state.fix_is_running && <Reasons state={state} />}
        {state.step === 'main-finished' && <Ending.Details state={state} choices={choices} />}
        {showBoard && <Board store={state.store!} order={state.order} />}
      </div>
    </div>
  )
}

function useBuy(act: Act): [(sku: Sku) => Promise<void>, boolean] {
  const [buying, setBuying] = useState(false)
  return [async sku => { setBuying(true); await act(() => api.buy(sku)); window.setTimeout(() => setBuying(false), 2000) }, buying]
}

function Shop({ state, act, kind }: { state: StartState; act: Act; kind: Kind }) {
  const [wait, setWait] = useState<Wait>('quick')
  const [skipped, setSkipped] = useState(false)
  const [buy, buying] = useBuy(act)
  if (!state.store) return <p>The store is starting. This takes a few seconds.</p>
  if (!state.order && !skipped) {
    return (
      <>
        <Products onBuy={buy} disabled={buying} />
        <button type="button" className="link" onClick={() => setSkipped(true)}>Break the store without buying</button>
      </>
    )
  }
  if (state.order?.status === 'PENDING') return null
  return (
    <>
      <WaitChoice {...{ wait }} normal={state.normal_seconds} needed={state.normal_seconds_needed} after={SECONDS_FROM_BREAK_TO_AGENT}
        ready="the AI starts" onChange={setWait} />
      <button type="button" className="danger big" onClick={() => act(() => api.start(kind, wait))}>Break the store</button>
      <p className="quiet">One of three real failures is picked at random. The page can always repair it.</p>
    </>
  )
}

function WhatComes({ wait }: { wait: Wait }) {
  return (
    <>
      <h2>What happens then</h2>
      <ol className="plan">
        <li>One of three real failures starts. The page does not say which one.</li>
        <li>You buy again and see what happens to your order.</li>
        <li>After {SECONDS_FROM_BREAK_TO_AGENT} seconds the AI starts. It sees only the last {wait === 'quick' ? '75 seconds' : '4 minutes'}.</li>
      </ol>
    </>
  )
}

function BuyAgain({ state, act }: { state: Extract<MainState, { step: 'main-broken' }>; act: Act }) {
  const [buy, buying] = useBuy(act)
  if (state.order) return null
  if (state.follows) return <p>The page picks a real order that waits.</p>
  return (
    <>
      <h2>Buy again</h2>
      <Products onBuy={buy} disabled={buying} />
      <button type="button" className="link" onClick={() => act(api.follow)}>Buy nothing and follow another order</button>
    </>
  )
}

function Checks({ steps }: { steps: AgentStep[] }) {
  return (
    <section>
      <h2>What the AI checks</h2>
      {steps.length === 0 && <p role="status">It is choosing its first check.</p>}
      <CheckList steps={steps} />
    </section>
  )
}

type Deciding = Extract<MainState, { step: 'main-deciding' }>

function Decide({ state, choices, act }: { state: Deciding; choices: Choices; act: Act }) {
  const [chosen, setChosen] = useState('')
  const [sending, setSending] = useState(false)
  const attempt = state.fixes.length + 1
  const approve = async (fix: string) => {
    setSending(true)
    await act(() => api.approveFix(attempt, fix))
    setSending(false)
    setChosen('')
  }
  if (state.repaired_by) return <button type="button" className="primary" onClick={() => act(api.leave)}>Show the ending now</button>
  if (isChecking(state)) return <p role="status"><b>{plainFix(choices, state.fixes.at(-1)?.fix ?? '')}</b> You approved this fix, and it is being checked.</p>

  const suggestion = state.agent.answer?.fix ?? ''
  const reset = <p className="quiet">If you do nothing, the failure ends by itself in {countdown(state.seconds_left)}.</p>
  if (suggests(choices, state) && !state.declined && !state.fixes.length) {
    return (
      <section>
        <h2>The fix</h2>
        <p className="fix">{plainFix(choices, suggestion)}</p>
        <p>What it does: {choices.fix_effects[suggestion]}.</p>
        <div className="buttons">
          <button type="button" className="primary big" disabled={sending} onClick={() => approve(suggestion)}>Approve the fix</button>
          <button type="button" className="big" disabled={sending} onClick={() => act(api.decline)}>No, do not run it</button>
        </div>
        <p className="quiet">Nothing changes before you approve.</p>
        {reset}
      </section>
    )
  }
  const tried = new Set(state.fixes.map(fix => fix.fix))
  return (
    <section>
      {state.can_try_a_fix && (
        <form onSubmit={event => { event.preventDefault(); approve(chosen) }}>
          <fieldset className="fixes">
            <legend>Choose a fix. Try {attempt} of {state.max_fixes}.</legend>
            {Object.keys(choices.fixes).filter(fix => !tried.has(fix)).map(fix => (
              <label key={fix}>
                <input type="radio" name="fix" checked={chosen === fix} onChange={() => setChosen(fix)} />
                <span>{plainFix(choices, fix)}{fix === suggestion && <small>This is what the AI suggested.</small>}{chosen === fix && <small>What it does: {choices.fix_effects[fix]}.</small>}</span>
              </label>
            ))}
          </fieldset>
          <button type="submit" className="primary big" disabled={!chosen || sending}>Approve this fix</button>
        </form>
      )}
      <button type="button" className={state.can_try_a_fix ? 'link' : 'primary big'} onClick={() => act(api.leave)}>Stop and show what was really broken</button>
      {reset}
    </section>
  )
}
