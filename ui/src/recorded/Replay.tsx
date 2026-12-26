import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Board } from '../Board'
import { EndingDetails, WhatWasBroken, decision } from '../Ending'
import { Reasons } from '../Findings'
import { clock } from '../format'
import { plainFix } from '../plain'
import { headline } from '../story'
import { Checks, StoryFrame, useInvestigation } from '../StoryFrame'
import { Decide } from './Decide'
import { RecordedBar } from './RecordedBar'
import { SECONDS_WORTH_A_NOTE, afterDecision, day, ending, isDecision, leftOut, moments, nextFrame, pauseBefore, recordedFix, speed, type Recording } from './frames'

interface Props {
  recording: Recording
  nav: ReactNode
  onAnother: () => void
}

export function Replay({ recording, nav, onAnother }: Props) {
  const all = useMemo(() => moments(recording), [recording])
  const [index, setIndex] = useState(0)
  const [skipped, setSkipped] = useState(0)
  const [paused, setPaused] = useState(false)
  const state = all[index]!
  const choices = recording.choices!
  const last = index === all.length - 1
  const waits = isDecision(all, index)
  const { steps, allShown, investigating, screen } = useInvestigation(state)

  useEffect(() => {
    if (paused || waits || last) return
    const next = nextFrame(all, index)
    const timer = window.setTimeout(() => {
      const left = leftOut(all, index, next)
      if (left > SECONDS_WORTH_A_NOTE) setSkipped(left)
      // The steps after the wait are complete again, so the note goes away with it.
      else if (all[next]!.step !== 'main-waiting') setSkipped(0)
      setIndex(next)
    }, pauseBefore(all, index, next))
    return () => window.clearTimeout(timer)
  }, [all, index, paused, waits, last])

  const go = (to: number) => { setSkipped(0); setPaused(false); setIndex(to) }
  const pace = waits || (last && !recording.problem) ? '' : paused ? 'paused' : skipped ? `${skipped} seconds of normal orders left out` : speed(state) > 1 ? `shown ${speed(state)} times faster` : 'shown in real time'
  const side = (
    <>
      {(state.step === 'start' || state.step === 'main-waiting') && <WhatHappens />}
      {investigating && <Checks steps={steps} />}
      {!investigating && state.step === 'main-deciding' && (waits
        ? <Decide key={index} {...{ state, choices }} recorded={recordedFix(all, index)} onRecorded={() => go(afterDecision(all, index))} onEnding={() => go(ending(all))} />
        : state.fixes.length > 0 && <p role="status"><b>{plainFix(choices, state.fixes.at(-1)!.fix)}</b> A script approved this fix in the recording.</p>)}
      {state.step === 'main-finished' && (
        <WhatWasBroken state={state} choices={choices}><Onward onAnother={onAnother} /></WhatWasBroken>
      )}
      {last && recording.problem && (
        <section>
          <h2>The recording ends here</h2>
          <p>This round broke off for a technical reason: {recording.problem}</p>
          <Onward onAnother={onAnother} />
        </section>
      )}
    </>
  )
  const undecided = !investigating && state.step === 'main-deciding' && state.fixes.length === 0 && !state.fix_is_running
  return (
    <>
      <RecordedBar text={`Round ${recording.number}, recorded on ${day(recording.recorded_at)} with ${recording.model}. Nothing here is live.`}>
        <span className="clock">{clock(state.now * 1000)} UTC{pace && `, ${pace}`}</span>
        {!waits && !last && (
          <>
            <button type="button" onClick={() => setPaused(!paused)}>{paused ? 'Go on' : 'Pause'}</button>
            <button type="button" onClick={() => go(skipTo(all, index))}>Skip ahead</button>
          </>
        )}
      </RecordedBar>
      <StoryFrame words={headline(state, choices, allShown, true)} {...{ screen, nav, side }} store={state.store} order={state.order} now={state.now}>
        {undecided && <Reasons state={state} />}
        {state.step === 'main-finished' && <EndingDetails state={state} choices={choices} decided={decision(state, choices, 'A script')} />}
        {state.store && !undecided && state.step !== 'main-finished' && <Board store={state.store} order={state.order} />}
      </StoryFrame>
    </>
  )
}

/** To the next step, the next decision or the ending, whichever comes first. */
function skipTo(all: ReturnType<typeof moments>, index: number): number {
  const next = all.findIndex((state, at) => at > index && (state.step !== all[index]!.step || isDecision(all, at)))
  return next < 0 ? all.length - 1 : next
}

function WhatHappens() {
  return (
    <>
      <h2>What happens in this round</h2>
      <ol className="plan">
        <li>A script buys something and breaks the store with one of three real failures.</li>
        <li>It buys again, and the order meets the failure.</li>
        <li>The AI looks for the reason. It is not told what was broken.</li>
        <li>You decide about its fix, and then you see what was really broken.</li>
      </ol>
    </>
  )
}

function Onward({ onAnother }: { onAnother: () => void }) {
  return (
    <div className="buttons">
      <button type="button" className="primary big" onClick={onAnother}>Watch another round</button>
      <a className="button big" href="#results">See all results</a>
    </div>
  )
}
