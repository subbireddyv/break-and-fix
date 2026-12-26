import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { amount, countdown, duration, winnerReason } from './format'

describe('numbers', () => {
  it('are short', () => {
    expect([0, 0.005155, 41.96, 1234.5, null].map(amount)).toEqual(['0', '0.00515', '42', '1235', 'none'])
    expect([61, 0.2, -5].map(countdown)).toEqual(['1:01', '0:01', '0:00'])
    expect([3049, 40.2, 0.337].map(duration)).toEqual(['3.0 s', '40 ms', '0.3 ms'])
  })
})

describe('the reason for the winner', () => {
  const both = (cause: [boolean, boolean], fix: [boolean, boolean]) =>
    winnerReason('visitor', { cause_right: cause[0], fix_right: fix[0] }, { cause_right: cause[1], fix_right: fix[1] })

  it('names the first thing that differs', () => {
    expect(both([true, false], [false, true])).toContain('cause and service')
    expect(both([true, true], [true, false])).toContain('fix')
    expect(both([true, true], [true, true])).toContain('speed')
  })
})

describe('the page source', () => {
  it('does not say which failures exist or how they are made', () => {
    const source = readdirSync('src').filter(file => /\.(tsx?|css)$/.test(file) && !file.includes('.test.')).map(file => readFileSync(`src/${file}`, 'utf8')).join('\n')
    for (const secret of ['slow-query', 'payment-errors', 'consumer-stopped', 'permission', 'locking', 'was stopped', 'end-blocking', 'restore-', 'start-inventory']) {
      expect(source).not.toContain(secret)
    }
    expect(source).not.toContain('console.')
  })
})
