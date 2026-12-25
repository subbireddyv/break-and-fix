import { describe, expect, it } from 'vitest'
import type { LogLine, Metric, Trace } from './api'
import { axisTop, filterLogs, filterTraces, groupMetrics, segments, title } from './data'

const metric = (name: string): Metric => ({ name, description: `${name}, per service`, start: 0, step: 10, series: {} })

describe('charts', () => {
  it('ends the axis at a round number above all values', () => {
    expect([[0], [null], [0.003], [3], [42, 7], [100]].map(axisTop)).toEqual([1, 1, 0.005, 5, 50, 100])
  })

  it('keeps gaps between values', () => {
    expect(segments([1, 2, null, null, 3])).toEqual([[[0, 1], [1, 2]], [[4, 3]]])
    expect(segments([null])).toEqual([])
  })

  it('shows every metric exactly once, also unknown ones', () => {
    const names = ['service_up', 'something_new', 'message_time']
    const shown = groupMetrics(names.map(metric)).flatMap(([, metrics]) => metrics.map(one => one.name))
    expect(shown.sort()).toEqual([...names].sort())
    expect(title(metric('message_time'))).toBe('message_time')
  })
})

describe('logs', () => {
  const lines: LogLine[] = [
    [1, 'orders', 'INFO', 'Order placed', 'abc'],
    [2, 'payments', 'WARN', 'Not saved', 'def'],
  ]
  const none = { service: '', level: '', text: '' }

  it('shows the newest line first', () => {
    expect(filterLogs(lines, none).map(line => line[0])).toEqual([2, 1])
  })

  it('filters by service, level, text and trace', () => {
    for (const filter of [{ service: 'orders' }, { level: 'INFO' }, { text: 'PLACED' }, { text: 'abc' }]) {
      expect(filterLogs(lines, { ...none, ...filter })).toEqual([lines[0]])
    }
  })
})

describe('traces', () => {
  const traces: Trace[] = [
    { id: 'quick', steps: [[0, 'orders', 'save', 20, null, null]] },
    { id: 'slow', steps: [[10, 'orders', 'save', 20, null, null], [500, 'inventory', 'reserve', 3000, 'UPDATE stock', null]] },
    { id: 'failed', steps: [[20, 'payments', 'charge', 5, null, '']] },
  ]
  const none = { service: '', failed: false, slow: false }

  it('measures from the first to the last step', () => {
    expect(filterTraces(traces, none).map(one => one.milliseconds)).toEqual([5, 3490, 20])
  })

  it('finds slow, failed and those of one service', () => {
    const ids = (filter: object) => filterTraces(traces, { ...none, ...filter }).map(one => one.trace.id)
    expect(ids({ slow: true })).toEqual(['slow'])
    expect(ids({ failed: true })).toEqual(['failed'])
    expect(ids({ service: 'inventory' })).toEqual(['slow'])
  })
})
