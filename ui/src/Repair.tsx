import { useState } from 'react'
import { api, type Choices, type Result } from './api'
import type { Act } from './App'
import { countdown, fixText } from './format'

export function Repair({ result, choices, act }: { result: Result; choices: Choices; act: Act }) {
  const [chosen, setChosen] = useState<string | null>(null)
  const [asking, setAsking] = useState(false)
  const next = result.fixes.length + 1
  const last = result.fixes.at(-1)
  const checking = result.fix_is_running || last?.result === 'checking'

  function hints(fix: string): string[] {
    const tried = result.fixes.findLast(one => one.fix === fix)
    return [
      result.visitor.answer.fix === fix && 'your answer',
      result.agent.answer?.fix === fix && "the agent's answer",
      tried?.result === 'not-recovered' && 'tried, did not help',
    ].filter(hint => typeof hint === 'string')
  }

  async function approve() {
    const fix = chosen!
    setAsking(false)
    setChosen(null)
    await act(() => api.approveFix(next, fix))
  }

  return (
    <aside className="panel" aria-label="Repair the store">
      <h2>Repair the store</h2>
      <p className="timer"><span role="timer">{countdown(result.seconds_left!)}</span> until the store repairs itself</p>

      <div role="status">
        {checking && <p className="notice">… The fix ran. Checking whether orders move again. This takes up to 30 seconds.</p>}
        {result.repaired_by && <p className="notice notice-good">✓ The store recovered. The fix was: {fixText(choices, result.repaired_by)}.</p>}
        {!checking && !result.repaired_by && last && <p className="notice notice-bad">✗ This did not help: {fixText(choices, last.fix)}.</p>}
      </div>

      {result.can_try_a_fix && !asking && (
        <form onSubmit={event => { event.preventDefault(); setAsking(true) }}>
          <fieldset>
            <legend>Choose a fix. Try {next} of {result.max_fixes}.</legend>
            {Object.entries(choices.fixes).map(([fix, text]) => (
              <label key={fix} className="option">
                <input type="radio" name="fix" value={fix} checked={chosen === fix} onChange={() => setChosen(fix)} />
                <span>{text}{hints(fix).map(hint => <span key={hint} className="tag">{hint}</span>)}</span>
              </label>
            ))}
          </fieldset>
          <button type="submit" className="primary" disabled={!chosen}>Continue</button>
        </form>
      )}
      {result.can_try_a_fix && asking && (
        <div className="approval" role="group" aria-label="Approve the fix">
          <p><b>This changes the store:</b></p>
          <p>{choices.fix_effects[chosen!]}.</p>
          <button type="button" className="primary" onClick={approve} autoFocus>Approve and run it</button>
          <button type="button" onClick={() => setAsking(false)}>Back</button>
        </div>
      )}
      {!result.can_try_a_fix && !checking && !result.repaired_by && <p>No more fixes can be tried in this round.</p>}
      {!checking && (
        <button type="button" className={result.repaired_by || !result.can_try_a_fix ? 'primary' : 'link'} onClick={() => act(api.leave)}>
          {result.repaired_by || !result.can_try_a_fix ? 'Show the result' : 'Skip the repair and show the result'}
        </button>
      )}
    </aside>
  )
}
