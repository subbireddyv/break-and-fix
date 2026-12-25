import type { LogLine, Metric, TraceStep } from './api'
import { Chart, Legend } from './Chart'
import { LogRow, Steps } from './Evidence'
import { countdown } from './format'
import { Store } from './Start'

const START = Date.UTC(2026, 0, 1, 12) / 1000
const wave = (base: number, size: number) => Array.from({ length: 25 }, (_, index) => base + size * Math.sin(index / 3))

const EXAMPLE_METRIC: Metric = {
  name: 'example', description: 'Example: visitors per second', start: START, step: 10,
  series: { orders: wave(6, 1), inventory: wave(4, 0.6), payments: wave(2, 0.4) },
}
const EXAMPLE_LINE: LogLine = [START * 1000 + 1250, 'orders', 'INFO', 'Example: a customer opened the page', null]
const EXAMPLE_STEPS: TraceStep[] = [
  [START * 1000, 'orders', 'example: first step', 40, null, null],
  [START * 1000 + 10, 'orders', 'example: a step inside it', 20, null, null],
  [START * 1000 + 60, 'inventory', 'example: next service', 30, null, null],
]

export function GettingReady({ secondsLeft, onLeave }: { secondsLeft: number; onLeave: () => void }) {
  return (
    <>
      <div className="hero">
        <h1 tabIndex={-1}>The store is getting ready</h1>
        <p className="big-number" role="timer">{countdown(secondsLeft)}</p>
        <p className="lead">
          The store first runs normally for four minutes, so that nothing from before is left in the evidence. Then it breaks. Use
          the time to see how to read the evidence. The page goes on by itself.
        </p>
        <button type="button" onClick={onLeave}>Cancel</button>
      </div>
      <h2>How to read the evidence</h2>
      <div className="lessons">
        <section>
          <h3>Metrics: numbers over time</h3>
          <Legend />
          <Chart metric={EXAMPLE_METRIC} />
          <p>Each service has its own line. Look for a line that changes its behavior. Point at a chart, or select it and use the arrow keys, to read the values.</p>
        </section>
        <section>
          <h3>Logs: what the services wrote down</h3>
          <ol className="logs"><LogRow line={EXAMPLE_LINE} /></ol>
          <p>INFO is normal work. WARN and ERROR mean that something went wrong.</p>
          <h3>Traces: the way of one order</h3>
          <Steps steps={EXAMPLE_STEPS} start={START * 1000} milliseconds={90} />
          <p>Each bar is one step. A long bar took a long time. A gap is time in which nobody worked on the order.</p>
        </section>
      </div>
      <Words />
      <Store />
    </>
  )
}

export function Words() {
  return (
    <details className="words">
      <summary>Words explained</summary>
      <dl>
        <dt>Kafka messages waiting</dt><dd>Messages that a service has not picked up yet.</dd>
        <dt>Connections that read from Kafka</dt><dd>How many mailboxes a service is watching.</dd>
        <dt>95th percentile</dt><dd>95 of 100 are at least as fast as this. It shows the slow ones without the rare extremes.</dd>
        <dt>Database connection</dt><dd>A line to the database. A service has a limited number, and each query needs one.</dd>
        <dt>Lock</dt><dd>Whoever changes data can hold it for a moment. Others who want to change it have to wait.</dd>
        <dt>Saved messages not sent yet</dt><dd>A service first saves a message in its own database and sends it to Kafka shortly after.</dd>
        <dt>Heap</dt><dd>The memory that a service uses for its data.</dd>
      </dl>
    </details>
  )
}
