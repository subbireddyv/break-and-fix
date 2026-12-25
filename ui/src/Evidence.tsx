import { useMemo, useState, type KeyboardEvent } from 'react'
import type { Evidence, LogLine, Service, TraceStep } from './api'
import { Chart, Legend, LineKey } from './Chart'
import { SERVICES, filterLogs, filterTraces, groupMetrics, type LogFilter, type TraceFilter, type TraceSummary } from './data'
import { clock, duration } from './format'

const TABS = ['Metrics', 'Logs', 'Traces'] as const
type Tab = (typeof TABS)[number]
const LINES_AT_ONCE = 100
const TRACES_AT_ONCE = 30
const STEPS_AT_ONCE = 60

export function EvidenceView({ evidence }: { evidence: Evidence }) {
  const [tab, setTab] = useState<Tab>('Metrics')
  const [openTrace, setOpenTrace] = useState<string | null>(null)

  function switchTab(event: KeyboardEvent) {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
    if (!move) return
    const next = TABS[(TABS.indexOf(tab) + move + TABS.length) % TABS.length]!
    setTab(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  return (
    <section aria-label="Evidence">
      <div className="tabs" role="tablist" aria-label="Kinds of evidence" onKeyDown={switchTab}>
        {TABS.map(name => (
          <button key={name} id={`tab-${name}`} role="tab" type="button" aria-selected={tab === name} aria-controls="evidence-panel"
            tabIndex={tab === name ? 0 : -1} onClick={() => setTab(name)}>{name}</button>
        ))}
      </div>
      <p className="quiet">
        From {clock(evidence.start * 1000)} to {clock(evidence.end * 1000)} UTC. The agent reads the same data from the same minutes.
      </p>
      <div id="evidence-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {tab === 'Metrics' && <Metrics evidence={evidence} />}
        {tab === 'Logs' && <Logs evidence={evidence} onOpenTrace={id => { setOpenTrace(id); setTab('Traces') }} />}
        {tab === 'Traces' && <Traces evidence={evidence} open={openTrace} onOpen={setOpenTrace} />}
      </div>
    </section>
  )
}

function Metrics({ evidence }: { evidence: Evidence }) {
  const [asTable, setAsTable] = useState(false)
  return (
    <>
      <div className="toolbar">
        <Legend />
        <label className="check"><input type="checkbox" checked={asTable} onChange={e => setAsTable(e.target.checked)} /> Show as tables</label>
      </div>
      {groupMetrics(evidence.metrics).map(([name, metrics]) => (
        <section key={name} className="metric-group">
          <h3>{name}</h3>
          <div className="charts">{metrics.map(metric => <Chart key={metric.name} metric={metric} asTable={asTable} />)}</div>
        </section>
      ))}
    </>
  )
}

function ServiceSelect({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <label>Service
      <select value={value} onChange={event => onChange(event.target.value)}>
        <option value="">All</option>
        {SERVICES.map(service => <option key={service}>{service}</option>)}
      </select>
    </label>
  )
}

export function LogRow({ line, onOpenTrace }: { line: LogLine; onOpenTrace?: (id: string) => void }) {
  const [at, service, level, text, trace] = line
  return (
    <li className={level === 'INFO' ? 'log' : 'log log-loud'}>
      <time>{clock(at, true)}</time>
      <span>{service}</span>
      <span className="level">{level}</span>
      <span className="log-text">{text}</span>
      {trace && onOpenTrace && (
        <button type="button" className="link" onClick={() => onOpenTrace(trace)} aria-label={`Show the trace of ${text.slice(0, 60)}`}>trace</button>
      )}
    </li>
  )
}

function Logs({ evidence, onOpenTrace }: { evidence: Evidence; onOpenTrace: (id: string) => void }) {
  const [filter, setFilter] = useState<LogFilter>({ service: '', level: '', text: '' })
  const [limit, setLimit] = useState(LINES_AT_ONCE)
  const levels = useMemo(() => [...new Set(evidence.logs.map(line => line[2]))].sort(), [evidence])
  const lines = useMemo(() => filterLogs(evidence.logs, filter), [evidence, filter])
  const change = (part: Partial<LogFilter>) => { setFilter({ ...filter, ...part }); setLimit(LINES_AT_ONCE) }
  return (
    <>
      <div className="toolbar">
        <ServiceSelect value={filter.service} onChange={service => change({ service })} />
        <label>Level
          <select value={filter.level} onChange={event => change({ level: event.target.value })}>
            <option value="">All</option>
            {levels.map(level => <option key={level}>{level}</option>)}
          </select>
        </label>
        <label className="grow">Search
          <input type="search" value={filter.text} onChange={event => change({ text: event.target.value })} placeholder="Part of a line or an order id" />
        </label>
      </div>
      <p className="quiet" role="status">{lines.length} of {evidence.logs.length} lines, newest first. The agent sees at most 40 lines per search.</p>
      <ol className="logs">
        <li className="log-edge">The evidence ends at {clock(evidence.end * 1000, true)}</li>
        {lines.slice(0, limit).map((line, index) => <LogRow key={index} line={line} onOpenTrace={onOpenTrace} />)}
      </ol>
      {lines.length > limit && <button type="button" onClick={() => setLimit(limit + LINES_AT_ONCE)}>Show older lines</button>}
    </>
  )
}

interface TracesProps {
  evidence: Evidence
  open: string | null
  onOpen: (id: string | null) => void
}

function Traces({ evidence, open, onOpen }: TracesProps) {
  const [filter, setFilter] = useState<TraceFilter>({ service: '', failed: false, slow: false })
  const [limit, setLimit] = useState(TRACES_AT_ONCE)
  const [only, setOnly] = useState(open)
  const found = useMemo(() => filterTraces(evidence.traces, filter), [evidence, filter])
  const shown = only ? filterTraces(evidence.traces, { service: '', failed: false, slow: false }).filter(({ trace }) => trace.id === only) : found
  return (
    <>
      {only ? (
        <div className="toolbar"><button type="button" onClick={() => setOnly(null)}>Show all traces</button></div>
      ) : (
        <div className="toolbar">
          <ServiceSelect value={filter.service} onChange={service => setFilter({ ...filter, service })} />
          <label className="check"><input type="checkbox" checked={filter.failed} onChange={e => setFilter({ ...filter, failed: e.target.checked })} /> Only with a failed step</label>
          <label className="check"><input type="checkbox" checked={filter.slow} onChange={e => setFilter({ ...filter, slow: e.target.checked })} /> Only longer than 1 second</label>
        </div>
      )}
      <p className="quiet" role="status">{shown.length} of {evidence.traces.length} traces, newest first. Each one follows one order. Steps after the evidence ends are not shown.</p>
      <ul className="traces">
        {shown.slice(0, limit).map(summary => (
          <TraceRow key={summary.trace.id} summary={summary} open={open === summary.trace.id}
            onToggle={() => onOpen(open === summary.trace.id ? null : summary.trace.id)} />
        ))}
      </ul>
      {shown.length === 0 && <p>No trace fits.</p>}
      {shown.length > limit && <button type="button" onClick={() => setLimit(limit + TRACES_AT_ONCE)}>Show older traces</button>}
    </>
  )
}

function TraceRow({ summary, open, onToggle }: { summary: TraceSummary; open: boolean; onToggle: () => void }) {
  const { trace, start, milliseconds, failed } = summary
  const services = SERVICES.filter(service => trace.steps.some(step => step[1] === service))
  return (
    <li>
      <button type="button" className="trace-head" aria-expanded={open} onClick={onToggle}>
        <time>{clock(start, true)}</time>
        <span className="trace-services">{services.join(', ')}</span>
        <span>{trace.steps.length} steps</span>
        <b>{duration(milliseconds)}</b>
        {failed && <span className="tag tag-bad">! failed step</span>}
      </button>
      {open && <Steps steps={trace.steps} start={start} milliseconds={milliseconds} />}
    </li>
  )
}

export function Steps({ steps, start, milliseconds }: { steps: TraceStep[]; start: number; milliseconds: number }) {
  const [all, setAll] = useState(false)
  return (
    <>
      <ol className="steps">
        {(all ? steps : steps.slice(0, STEPS_AT_ONCE)).map(([at, service, name, length, query, error], index) => (
          <li key={index}>
            <span className="step-name"><LineKey service={service as Service} />{service}: {name}</span>
            <span className="step-time">{duration(length)}</span>
            <svg className="step-bar" width="100%" height="8" aria-hidden="true">
              <rect className={`bar-${service}`} x={`${((at - start) / milliseconds) * 100}%`} width={`${Math.max(0.5, (length / milliseconds) * 100)}%`} height="8" rx="2" />
            </svg>
            {query && <code>{query}</code>}
            {error !== null && <span className="step-error">! failed: {error}</span>}
          </li>
        ))}
      </ol>
      {!all && steps.length > STEPS_AT_ONCE && <button type="button" onClick={() => setAll(true)}>Show all {steps.length} steps</button>}
    </>
  )
}
