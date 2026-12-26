import { useEffect, useRef, type ReactNode } from 'react'
import type { AgentStep, FollowedOrder, MainState, StartState, Store } from './api'
import { CheckList } from './Findings'
import { Scene } from './Scene'
import { isChecking, type Headline } from './story'
import { useMedia } from './useMedia'
import { useShownSteps } from './useShownSteps'

interface FrameProps {
  words: Headline
  /** A new value takes people who use a keyboard or a screen reader to the headline. */
  screen: string
  store: Store | null
  order: FollowedOrder | null
  now: number
  nav: ReactNode
  /** Next to the store, below the headline. */
  side: ReactNode
  children?: ReactNode
}

/** The colored top with the headline, and the model store as the largest thing on the page. */
export function StoryFrame({ words, screen, store, order, now, nav, side, children }: FrameProps) {
  const heading = useRef<HTMLHeadingElement>(null)
  const first = useRef(true)
  useEffect(() => {
    if (!first.current) {
      window.scrollTo(0, 0)
      heading.current?.focus({ preventScroll: true })
    }
    first.current = false
  }, [screen])
  // A button that was used is gone, so the focus needs a new place.
  const id = order?.id
  useEffect(() => { if (document.activeElement === document.body && id) heading.current?.focus({ preventScroll: true }) }, [id])
  return (
    <div className={`story ${words.tone}`}>
      <div className="sky">
        {nav}
        <div className="head">
          <h1 ref={heading} tabIndex={-1}>{words.title}</h1>
          <p>{words.lead}</p>
        </div>
      </div>
      <div className="stage"><Scene store={store} order={order} now={now} /></div>
      <div className="below">
        <div className="side">{side}</div>
        {children}
      </div>
    </div>
  )
}

/** Which checks of the agent are shown, and whether the page still shows them one after the other. */
export function useInvestigation(state: StartState | MainState) {
  const still = useMedia('(prefers-reduced-motion: reduce)')
  const steps = 'steps' in state ? state.steps : []
  const shown = useShownSteps(steps.length, state.step === 'main-broken' || state.step === 'main-investigating', still)
  const investigating = state.step === 'main-investigating' || (state.step === 'main-deciding' && shown < steps.length)
  // The words change with every second. Only a new kind of headline is worth an announcement.
  const screen = investigating ? 'main-investigating' : state.step === 'main-deciding'
    ? `${state.step}-${state.fixes.length}-${state.declined}-${isChecking(state)}-${state.repaired_by}` : state.step
  return { steps: steps.slice(0, shown), allShown: shown >= steps.length, investigating, screen }
}

export function Checks({ steps }: { steps: AgentStep[] }) {
  return (
    <section>
      <h2>What the AI checks</h2>
      {steps.length === 0 && <p role="status">It is choosing its first check.</p>}
      <CheckList steps={steps} />
    </section>
  )
}
