import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import type { Metric, Service } from './api'
import { SERVICES, axisTop, segments, title } from './data'
import { amount, clock } from './format'

const HEIGHT = 110
const LEFT = 40
const RIGHT = 8
const TOP = 8
const BOTTOM = 18

/** A short piece of the line of a service. Each service has its own dash pattern, so color is never the only sign. */
export function LineKey({ service }: { service: Service }) {
  return (
    <svg className="line-key" width="26" height="8" aria-hidden="true">
      <line x1="1" y1="4" x2="25" y2="4" className={`line line-${service}`} />
    </svg>
  )
}

export function Legend() {
  return (
    <ul className="legend" aria-label="Lines in the charts">
      {SERVICES.map(service => <li key={service}><LineKey service={service} /> {service}</li>)}
    </ul>
  )
}

function useWidth() {
  const element = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(320)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(200, entry!.contentRect.width)))
    observer.observe(element.current!)
    return () => observer.disconnect()
  }, [])
  return [element, width] as const
}

interface ChartProps {
  metric: Metric
  /** Seconds at which a labeled line is drawn. */
  mark?: { at: number; label: string }
  asTable?: boolean
}

export function Chart({ metric, mark, asTable = false }: ChartProps) {
  const heading = useId()
  const services = SERVICES.filter(service => metric.series[service])
  const count = Math.max(0, ...services.map(service => metric.series[service]!.length))
  const times = Array.from({ length: count }, (_, index) => clock((metric.start + index * metric.step) * 1000))
  return (
    <figure className="chart" aria-labelledby={heading}>
      <figcaption id={heading}>{title(metric)}</figcaption>
      {count === 0 ? <p className="quiet">No values in this time.</p>
        : asTable ? <ValueTable {...{ metric, services, times }} />
          : <Lines {...{ metric, services, times, mark }} label={heading} />}
    </figure>
  )
}

interface PartProps {
  metric: Metric
  services: Service[]
  times: string[]
}

function Lines({ metric, services, times, mark, label }: PartProps & { mark: ChartProps['mark']; label: string }) {
  const [frame, width] = useWidth()
  const [selected, setSelected] = useState<number | null>(null)
  const last = times.length - 1
  const shown = Math.min(selected ?? last, last)
  const top = axisTop(services.flatMap(service => metric.series[service]!))
  const x = (index: number) => LEFT + (index / Math.max(1, last)) * (width - LEFT - RIGHT)
  const y = (value: number) => TOP + (1 - value / top) * (HEIGHT - TOP - BOTTOM)
  const markIndex = mark && (mark.at - metric.start) / metric.step

  function point(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    const share = (event.clientX - box.left - LEFT) / (width - LEFT - RIGHT)
    setSelected(Math.min(last, Math.max(0, Math.round(share * last))))
  }

  function move(event: KeyboardEvent) {
    const steps: Record<string, number> = { ArrowLeft: shown - 1, ArrowRight: shown + 1, Home: 0, End: last }
    const next = steps[event.key]
    if (next === undefined) return
    event.preventDefault()
    setSelected(Math.min(last, Math.max(0, next)))
  }

  return (
    <div ref={frame} className="chart-body" tabIndex={0} role="slider" aria-labelledby={label} aria-valuemin={0}
      aria-valuemax={last} aria-valuenow={shown} onKeyDown={move} onBlur={() => setSelected(null)}
      aria-valuetext={`${times[shown]}: ${services.map(s => `${s} ${amount(metric.series[s]![shown])}`).join(', ')}`}>
      <svg width={width} height={HEIGHT} aria-hidden="true" onPointerMove={point} onPointerDown={point}
        onPointerLeave={() => setSelected(null)}>
        {[0, top / 2, top].map(value => (
          <g key={value}>
            <line x1={LEFT} x2={width - RIGHT} y1={y(value)} y2={y(value)} className="grid" />
            <text x={LEFT - 6} y={y(value) + 4} textAnchor="end">{amount(value)}</text>
          </g>
        ))}
        <text x={LEFT} y={HEIGHT - 3}>{times[0]}</text>
        <text x={width - RIGHT} y={HEIGHT - 3} textAnchor="end">{times[last]}</text>
        {mark && markIndex! >= 0 && markIndex! <= last && (
          <g>
            <line x1={x(markIndex!)} x2={x(markIndex!)} y1={TOP} y2={HEIGHT - BOTTOM} className="mark" />
            <text x={x(markIndex!) - 5} y={TOP + 9} textAnchor="end">{mark.label}</text>
          </g>
        )}
        {services.map(service => segments(metric.series[service]!).map(points => (
          <polyline key={`${service}-${points[0]![0]}`} className={`line line-${service}`}
            points={points.map(([index, value]) => `${x(index)},${y(value)}`).join(' ')} />
        )))}
        {selected !== null && <line x1={x(shown)} x2={x(shown)} y1={TOP} y2={HEIGHT - BOTTOM} className="cursor" />}
      </svg>
      <p className="readout" aria-hidden="true">
        <span>{selected === null ? 'At the end' : times[shown]}</span>
        {services.map(service => (
          <span key={service}><LineKey service={service} />{service} <b>{amount(metric.series[service]![shown])}</b></span>
        ))}
      </p>
    </div>
  )
}

function ValueTable({ metric, services, times }: PartProps) {
  return (
    <div className="table-frame" tabIndex={0} role="group" aria-label={`Values of ${title(metric)}`}>
      <table>
        <thead><tr><th scope="col">Time</th>{services.map(service => <th scope="col" key={service}>{service}</th>)}</tr></thead>
        <tbody>
          {times.map((time, index) => (
            <tr key={time}>
              <th scope="row">{time}</th>
              {services.map(service => <td key={service}>{amount(metric.series[service]![index])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
