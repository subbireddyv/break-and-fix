import type { LogLine, Metric, Service, Trace } from './api'

export const SERVICES: Service[] = ['orders', 'inventory', 'payments']

/** The same groups in every round, so that their order gives no hint. */
export const METRIC_GROUPS: [string, string[]][] = [
  ['Messages between the services', [
    'kafka_messages_waiting', 'kafka_readers', 'message_rate', 'message_errors', 'message_time', 'outbox_messages_waiting',
  ]],
  ['Database', [
    'database_query_time', 'database_lock_waits', 'database_connections_in_use', 'database_connections_waited_for',
    'database_connections_limit',
  ]],
  ['Requests from customers', ['http_request_rate', 'http_request_errors', 'http_request_time']],
  ['Health of the services', ['service_up', 'memory_used', 'memory_limit']],
]

/** Nothing that the server sends may be missing on the page, so new metrics land in a group of their own. */
export function groupMetrics(metrics: Metric[]): [string, Metric[]][] {
  const grouped = METRIC_GROUPS.map(([title, names]): [string, Metric[]] => [
    title, names.flatMap(name => metrics.filter(metric => metric.name === name)),
  ])
  const known = new Set(METRIC_GROUPS.flatMap(([, names]) => names))
  const others = metrics.filter(metric => !known.has(metric.name))
  return others.length ? [...grouped, ['Other', others]] : grouped
}

export function title(metric: Metric): string {
  return metric.description.replace(/, per (reading )?service$/, '')
}

/** The smallest of 1, 2 or 5 times a power of ten that is not below the value. */
export function axisTop(values: (number | null)[]): number {
  const top = Math.max(0, ...values.map(value => value ?? 0))
  if (top === 0) return 1
  const power = 10 ** Math.floor(Math.log10(top))
  return Number(([1, 2, 5, 10].find(factor => factor * power >= top)! * power).toPrecision(1))
}

/** Splits a line where values are missing, so that a gap stays visible. */
export function segments(values: (number | null)[]): [number, number][][] {
  const found: [number, number][][] = []
  let current: [number, number][] = []
  values.forEach((value, index) => {
    if (value !== null) {
      current.push([index, value])
    } else if (current.length) {
      found.push(current)
      current = []
    }
  })
  return current.length ? [...found, current] : found
}

export interface LogFilter {
  service: string
  level: string
  text: string
}

export function filterLogs(lines: LogLine[], filter: LogFilter): LogLine[] {
  const text = filter.text.trim().toLowerCase()
  return lines
    .filter(([, service, level, line, trace]) =>
      (!filter.service || service === filter.service) &&
      (!filter.level || level === filter.level) &&
      (!text || line.toLowerCase().includes(text) || trace === text))
    .reverse()
}

export interface TraceSummary {
  trace: Trace
  start: number
  milliseconds: number
  failed: boolean
}

export function summarize(trace: Trace): TraceSummary {
  const start = Math.min(...trace.steps.map(step => step[0]))
  const end = Math.max(...trace.steps.map(step => step[0] + step[3]))
  return { trace, start, milliseconds: end - start, failed: trace.steps.some(step => step[5] !== null) }
}

export interface TraceFilter {
  service: string
  failed: boolean
  slow: boolean
}

export const SLOW_MILLISECONDS = 1000

export function filterTraces(traces: Trace[], filter: TraceFilter): TraceSummary[] {
  return traces
    .map(summarize)
    .filter(({ trace, failed, milliseconds }) =>
      (!filter.service || trace.steps.some(step => step[1] === filter.service)) &&
      (!filter.failed || failed) &&
      (!filter.slow || milliseconds >= SLOW_MILLISECONDS))
    .reverse()
}
