import type { AgentStep, Choices, Metric, Service, Stop } from './api'
import { SERVICES } from './data'
import { amount } from './format'

const NAMES: Record<string, string> = { orders: 'Orders', inventory: 'Inventory', payments: 'Payments', confirmed: 'Done', rejected: 'Sent back' }

export function stopName(stop: Stop | string): string {
  return NAMES[stop] ?? 'One stop'
}

export function plainCause(choices: Choices, cause: string, service: string): string {
  return choices.plain_causes[cause]?.replace('{stop}', stopName(service)) ?? choices.causes[cause] ?? 'It is not sure.'
}

export function plainFix(choices: Choices, fix: string): string {
  return choices.plain_fixes[fix] ?? choices.fixes[fix] ?? 'No fix.'
}

/** What a metric answers, how to say its value, and the smallest change worth mentioning. */
const METRICS: Record<string, [string, (value: string) => string, number]> = {
  database_connections_in_use: ['How busy are the lines to the database?', value => `${value} in use`, 2],
  database_connections_limit: ['How many lines to the database are allowed?', value => value, 1],
  database_connections_waited_for: ['Does anyone wait for a line to the database?', value => `${value} waiting`, 1],
  database_lock_waits: ['Does a database job block others?', value => `${value} blocked`, 1],
  database_query_time: ['How long does the database take?', value => `${value} seconds`, 0.05],
  http_request_errors: ['Does the shop turn customers away?', value => `${value} per second`, 0.05],
  http_request_rate: ['How many requests come in?', value => `${value} per second`, 0.5],
  http_request_time: ['How fast does the shop answer?', value => `${value} seconds`, 0.05],
  kafka_messages_waiting: ['Where are orders waiting?', value => `${value} waiting`, 2],
  kafka_readers: ['Does every stop still pick up its orders?', value => `${value} reading orders`, 1],
  memory_cleaning_time: ['How long does each stop stand still to free memory?', value => `${value} of the time`, 0.05],
  memory_limit: ['How much memory may each stop use?', value => `${value} MB`, 50],
  memory_used: ['How much memory is in use?', value => `${value} MB`, 60],
  message_errors: ['Which stop has failed tries?', value => `${value} per second`, 0.05],
  message_rate: ['How many orders does each stop handle?', value => `${value} per second`, 0.3],
  message_time: ['How long does each stop need per order?', value => `${value} seconds`, 0.05],
  outbox_check_interval: ['How often does each stop look for messages to send?', value => `every ${value} seconds`, 1],
  outbox_messages_waiting: ['Is anything stuck on the way out?', value => `${value} stuck`, 2],
  service_up: ['Is every stop running?', value => (value === '1' ? 'running' : 'not running'), 1],
}

export interface Finding {
  question: string
  result: string
  changed: boolean
  /** The line that the result talks about. */
  values: number[]
}

export function question(metric: string): string {
  return METRICS[metric]?.[0] ?? metric
}

/** Says what the numbers of one step did, and nothing about what that means. */
export function finding(step: AgentStep): Finding {
  if (!step.series) {
    const lines = step.lines ?? 0
    const [ask, unit] = {
      search_logs: [`What did ${step.arguments.service ? stopName(String(step.arguments.service)) : 'every stop'} write down?`, 'notes'],
      find_traces: ['Which orders took long or failed?', 'steps found'],
      read_trace: ['What happened to one single order?', 'steps read'],
    }[step.tool] ?? [step.tool, 'lines']
    return { question: ask!, result: step.worked ? `${lines} ${unit}` : 'this check did not work', changed: false, values: [] }
  }
  const [ask, say, smallest] = METRICS[String(step.arguments.name)] ?? [String(step.arguments.name), (value: string) => value, 1]
  let best: { service: Service; values: number[]; size: number } | null = null
  for (const service of SERVICES) {
    const values = step.series[service]?.map(([, value]) => value)
    if (!values?.length) continue
    const change = Math.abs(values.at(-1)! - middle(values.slice(0, 3)))
    // As a share of the largest value, so that a line that doubles counts more than a large one that wobbles.
    const size = change >= smallest ? change / Math.max(...values) : 0
    if (!best || size > best.size) best = { service, values, size }
  }
  if (!best) return { question: ask, result: 'no numbers', changed: false, values: [] }
  const changed = best.size > 0.3
  const result = changed ? `${say(amount(best.values.at(-1)))} at ${stopName(best.service)}` : 'no big change'
  return { question: ask, result, changed, values: best.values }
}

function middle(values: number[]): number {
  return [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)]!
}

const STEP_SECONDS = 10
const DAY = 24 * 60 * 60

/** The metric of a step in the form that the charts use. A missing time stays a gap. */
export function toMetric(step: AgentStep): Metric {
  const seconds = (clock: string) => clock.split(':').reduce((sum, part) => sum * 60 + Number(part), 0)
  const points = Object.entries(step.series!) as [Service, [string, number][]][]
  const times = points.flatMap(([, values]) => values.map(([clock]) => seconds(clock)))
  // Around midnight the clock starts again at zero, and the late times are the earlier ones.
  const overMidnight = Math.max(...times) - Math.min(...times) > DAY / 2
  const start = Math.min(...(overMidnight ? times.filter(time => time > DAY / 2) : times))
  const index = (clock: string) => Math.round(((seconds(clock) - start + DAY) % DAY) / STEP_SECONDS)
  const series = Object.fromEntries(points.map(([service, values]) => {
    const line: (number | null)[] = Array(index(values.at(-1)![0]) + 1).fill(null)
    values.forEach(([clock, value]) => { line[index(clock)] = value })
    return [service, line]
  }))
  return { name: String(step.arguments.name), description: question(String(step.arguments.name)), start, step: STEP_SECONDS, series }
}
