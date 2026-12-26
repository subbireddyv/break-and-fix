import { useState, type KeyboardEvent, type PointerEvent } from 'react'
import { axisTop } from './data'
import { clock } from './format'
import { useWidth } from './useWidth'

const HEIGHT = 240
const LEFT = 40
const RIGHT = 16
const TOP = 66
const BOTTOM = 26
const LETTER = 8

interface Props {
  history: [number, number][]
  marks: { at: number; label: string }[]
}

/** How many orders waited during the whole round. One line, so the heading names it. */
export function HistoryChart({ history, marks }: Props) {
  const [frame, width] = useWidth()
  const [selected, setSelected] = useState<number | null>(null)
  if (history.length < 2) return null
  const [first, last] = [history[0]![0], history.at(-1)![0]]
  const top = axisTop(history.map(([, count]) => count))
  const x = (at: number) => LEFT + ((at - first) / (last - first)) * (width - LEFT - RIGHT)
  const y = (count: number) => TOP + (1 - count / top) * (HEIGHT - TOP - BOTTOM)
  const line = history.map(([at, count]) => `${x(at).toFixed(1)},${y(count).toFixed(1)}`).join(' ')
  const shown = Math.min(selected ?? history.length - 1, history.length - 1)
  const [shownAt, shownCount] = history[shown]!

  function point(event: PointerEvent<SVGSVGElement>) {
    const at = first + ((event.clientX - event.currentTarget.getBoundingClientRect().left - LEFT) / (width - LEFT - RIGHT)) * (last - first)
    setSelected(history.reduce((best, [time], index) => (Math.abs(time - at) < Math.abs(history[best]![0] - at) ? index : best), 0))
  }

  function move(event: KeyboardEvent) {
    const next = { ArrowLeft: shown - 5, ArrowRight: shown + 5, Home: 0, End: history.length - 1 }[event.key]
    if (next === undefined) return
    event.preventDefault()
    setSelected(Math.min(history.length - 1, Math.max(0, next)))
  }

  return (
    <section className="history" aria-labelledby="history">
      <h2 id="history">How many orders waited</h2>
      <div ref={frame} tabIndex={0} role="slider" aria-labelledby="history" aria-valuemin={0} aria-valuemax={history.length - 1} aria-valuenow={shown}
        aria-valuetext={`${clock(shownAt * 1000)}: ${shownCount} orders waited. ${marks.map(mark => `${mark.label} at ${clock(mark.at * 1000)}`).join(', ')}.`}
        onKeyDown={move} onBlur={() => setSelected(null)}>
        <svg width={width} height={HEIGHT} aria-hidden="true" onPointerMove={point} onPointerDown={point} onPointerLeave={() => setSelected(null)}>
          {[0, top / 2, top].map(value => (
            <g key={value}>
              <line x1={LEFT} x2={width - RIGHT} y1={y(value)} y2={y(value)} className="grid" />
              <text x={LEFT - 8} y={y(value) + 5} textAnchor="end">{value}</text>
            </g>
          ))}
          <polygon className="history-area" points={`${x(first)},${y(0)} ${line} ${x(last)},${y(0)}`} />
          <polyline className="history-line" points={line} />
          {marks.map(({ at, label }, index) => {
            const place = x(at)
            const row = 14 + (index % 3) * 18
            const end = place + label.length * LETTER > width
            return (
              <g key={label}>
                <line x1={place} x2={place} y1={row + 4} y2={HEIGHT - BOTTOM} className="mark" />
                <text className="mark-label" x={place} y={row} textAnchor={end ? 'end' : 'start'}>{label}</text>
              </g>
            )
          })}
          <text x={LEFT} y={HEIGHT - 6}>{clock(first * 1000)}</text>
          <text x={width - RIGHT} y={HEIGHT - 6} textAnchor="end">{clock(last * 1000)}</text>
          {selected !== null && <><line x1={x(shownAt)} x2={x(shownAt)} y1={TOP} y2={HEIGHT - BOTTOM} className="cursor" /><circle cx={x(shownAt)} cy={y(shownCount)} r="5" /></>}
        </svg>
        <p className="readout" aria-hidden="true"><span>{selected === null ? 'At the end' : clock(shownAt * 1000)}</span> <b>{shownCount} waiting</b></p>
      </div>
    </section>
  )
}
