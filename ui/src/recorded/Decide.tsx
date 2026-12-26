import { useState } from 'react'
import type { Choices, MainState } from '../api'
import { plainFix } from '../plain'
import { suggests } from '../story'

interface Props {
  state: Extract<MainState, { step: 'main-deciding' }>
  choices: Choices
  /** The fix that was approved in the recording, or null. */
  recorded: string | null
  onRecorded: () => void
  onEnding: () => void
}

const NO_FIX = ''

/** The visitor decides, but only what was recorded can be shown. */
export function Decide({ state, choices, recorded, onRecorded, onEnding }: Props) {
  const suggestion = suggests(choices, state) && !state.fixes.length ? state.agent.answer!.fix : null
  const [chosen, setChosen] = useState('')
  const [others, setOthers] = useState(suggestion === null)
  const [wanted, setWanted] = useState<string | null>(null)
  const choose = (fix: string) => ((fix || null) === recorded ? onRecorded() : setWanted(fix))

  if (wanted !== null) {
    return (
      <section role="status">
        <h2>That was not recorded</h2>
        <p>{wanted === NO_FIX ? 'You said no.' : `You chose: "${plainFix(choices, wanted)}"`}</p>
        <p>
          {recorded ? `In this round a script approved this fix: "${plainFix(choices, recorded)}"` : 'In this round nothing more was approved.'}
          {' '}Nobody tried your choice here, so this page cannot show what it would have done.
        </p>
        <div className="buttons">
          <button type="button" className="primary big" onClick={onRecorded}>Watch what was recorded</button>
          <button type="button" className="big" onClick={onEnding}>Go to the ending</button>
        </div>
      </section>
    )
  }
  if (suggestion !== null && !others) {
    return (
      <section>
        <h2>The fix</h2>
        <p className="fix">{plainFix(choices, suggestion)}</p>
        <p>What it does: {choices.fix_effects[suggestion]}.</p>
        <p><b>What would you do?</b> The recording waits for you.</p>
        <div className="buttons">
          <button type="button" className="primary big" onClick={() => choose(suggestion)}>Approve the fix</button>
          <button type="button" className="big" onClick={() => choose(NO_FIX)}>No, do not run it</button>
        </div>
        <button type="button" className="link" onClick={() => setOthers(true)}>Choose another fix</button>
      </section>
    )
  }
  const tried = new Set(state.fixes.map(fix => fix.fix))
  return (
    <form onSubmit={event => { event.preventDefault(); choose(chosen) }}>
      <fieldset className="fixes">
        <legend>Which fix would you choose? The recording waits for you.</legend>
        {Object.keys(choices.fixes).filter(fix => !tried.has(fix)).map(fix => (
          <label key={fix}>
            <input type="radio" name="fix" checked={chosen === fix} onChange={() => setChosen(fix)} />
            <span>{plainFix(choices, fix)}{fix === state.agent.answer?.fix && <small>This is what the AI suggested.</small>}</span>
          </label>
        ))}
      </fieldset>
      <button type="submit" className="primary big" disabled={!chosen}>Approve this fix</button>
      <button type="button" className="link" onClick={() => choose(NO_FIX)}>Approve nothing</button>
    </form>
  )
}
