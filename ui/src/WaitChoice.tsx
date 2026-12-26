import type { Wait } from './api'
import { countdown } from './format'

const NAMES: [Wait, string, string][] = [
  ['quick', 'Quick', 'sees the last 75 seconds'],
  ['full', 'Full', 'sees the last 4 minutes'],
]

interface Props {
  wait: Wait
  normal: number
  needed: Record<Wait, number>
  /** Seconds between the failure and the moment that people wait for. */
  after: number
  ready: string
  onChange: (wait: Wait) => void
}

/** Time in which the store already ran normally counts, so the real wait is often shorter. */
export function WaitChoice({ wait, normal, needed, after, ready, onChange }: Props) {
  return (
    <fieldset className="waits">
      <legend>How long do you want to wait?</legend>
      {NAMES.map(([name, title, sees]) => (
        <label key={name}>
          <input type="radio" name="wait" checked={wait === name} onChange={() => onChange(name)} />
          <span><b>{title}</b> {ready} in {countdown(Math.max(0, needed[name] - normal) + after)}<small>The AI {sees}.</small></span>
        </label>
      ))}
    </fieldset>
  )
}
