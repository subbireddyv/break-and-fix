import { execFileSync } from 'node:child_process'
import { mkdirSync } from 'node:fs'
import { expect, type Browser, type Page } from '@playwright/test'

export const DESKTOP = { width: 1280, height: 900 }
export const PHONE = { width: 390, height: 844 }
const SCREENSHOTS = 'screenshots'

export function compose(...command: string[]): string {
  return execFileSync('docker', ['compose', '-f', 'compose.yaml', '-f', 'infra/stand-in.yaml', ...command], { cwd: '..', encoding: 'utf8' })
}

export function setMode(mode: string) {
  compose('exec', '-T', 'model-gateway', 'sh', '-c', `echo ${mode} > /tmp/mode`)
}

export function storeStatus(): { failure: string | null; orders: string } {
  return JSON.parse(compose('exec', '-T', 'controls', 'faults', 'status'))
}

export interface Seen {
  replies: string[]
  console: string[]
}

/** Opens the page and notes everything that reaches the browser. */
export async function open(browser: Browser, viewport = DESKTOP, address = '/?test'): Promise<[Page, Seen]> {
  const context = await browser.newContext({ viewport, hasTouch: viewport === PHONE })
  const page = await context.newPage()
  const seen: Seen = { replies: [], console: [] }
  page.on('console', message => seen.console.push(message.text()))
  page.on('pageerror', error => seen.console.push(String(error)))
  page.on('response', async response => {
    const body = await response.text().catch(() => '')
    seen.replies.push(`${response.url()} ${JSON.stringify(response.headers())} ${body}`)
  })
  await page.goto(address)
  return [page, seen]
}

/** Two pictures: what fits on the screen, and the whole page. */
export async function picture(page: Page, name: string) {
  mkdirSync(SCREENSHOTS, { recursive: true })
  const size = page.viewportSize()!.width < 600 ? 'phone' : 'computer'
  await page.screenshot({ path: `${SCREENSHOTS}/${name}-${size}.png` })
  await page.screenshot({ path: `${SCREENSHOTS}/${name}-${size}-full.png`, fullPage: true })
  // Nothing may stick out to the side.
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
}

export const heading = (page: Page) => page.getByRole('heading', { level: 1 })

export async function start(page: Page) {
  await page.getByRole('button', { name: 'Start a round' }).click()
  await expect(heading(page)).toHaveText('The store is getting ready')
}

export async function waitForEvidence(page: Page) {
  await expect(heading(page)).toHaveText('What broke the store?', { timeout: 8 * 60 * 1000 })
}

export async function giveAnswer(page: Page, cause: string, service: string, fix: string) {
  await page.getByLabel('What is the cause?').selectOption(cause)
  await page.getByLabel('Which service has the problem?').selectOption(service)
  await page.getByLabel('Which fix would you try first?').selectOption(fix)
  await page.getByRole('button', { name: 'Give this answer' }).click()
}

export async function approve(page: Page, fix: string) {
  await page.getByRole('radio', { name: fix }).check()
  await page.getByRole('button', { name: 'Continue' }).click()
  await page.getByRole('button', { name: 'Approve and run it' }).click()
}

/** Everything that would give the answer away. "consumer-stopped" is also a choice on the list, so it is not here. */
export function expectNoSecrets(seen: Seen) {
  const everything = [...seen.replies, ...seen.console].join('\n')
  expect(everything.length).toBeGreaterThan(100_000)
  const secrets = ['slow-query', 'payment-errors', '"what_happened":', '"broke_at":', '"cause_right":', '"clues":', '"explanation":', '"confidence":"', 'fixed rules']
  // Only the names, because the whole text would fill the screen when this fails.
  expect(secrets.filter(secret => everything.includes(secret))).toEqual([])
  expect(seen.console).toEqual([])
}
