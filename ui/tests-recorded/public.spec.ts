/** The built public page in a real browser. Every recorded round is played, so a new recording is tested as well. */
import { readFileSync, readdirSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'

const PHONE = { width: 390, height: 844 }
const COMPUTER = { width: 1440, height: 900 }
const ROUNDS = 'recorded/public/rounds'
const recordings = readdirSync(ROUNDS).map(file => JSON.parse(readFileSync(`${ROUNDS}/${file}`, 'utf8')))
const results = JSON.parse(readFileSync('recorded/results.json', 'utf8'))
const runs = results.groups.find((group: { name: string }) => group.name === 'recordings').runs
const complete = recordings.filter(recording => !recording.problem)

interface Seen { requests: string[]; console: string[] }
const seen = new WeakMap<Page, Seen>()

test.beforeEach(({ page, baseURL }) => {
  const all: Seen = { requests: [], console: [] }
  seen.set(page, all)
  page.on('request', request => all.requests.push(request.url().replace(baseURL!, '')))
  page.on('console', message => all.console.push(message.text()))
  page.on('pageerror', error => all.console.push(error.message))
})

/** The page may only load its own files. That also shows that nothing is asked of a store or a model. */
test.afterEach(({ page }) => {
  const { requests, console } = seen.get(page)!
  expect(requests.filter(url => !/^(#.*|assets\/[\w.-]+|rounds\/\d+\.json)?$/.test(url))).toEqual([])
  expect(console).toEqual([])
})

const heading = (page: Page) => page.getByRole('heading', { level: 1 })
const skip = (page: Page) => page.getByRole('button', { name: 'Skip ahead' })
const recordedFixes = (recording: { frames: { set: { fixes?: { fix: string }[] } }[] }) =>
  recording.frames.flatMap(frame => (frame.set.fixes ? [frame.set.fixes] : [])).at(-1)!.map(fix => fix.fix)

async function expectLabel(page: Page) {
  await expect(page.getByText('Nothing here is live.')).toBeInViewport()
}

const decides = (page: Page) => page.getByText('The recording waits for you.')

async function skipToDecision(page: Page) {
  await expect(async () => {
    if (await skip(page).isVisible()) await skip(page).click({ timeout: 1000 })
    await expect(decides(page)).toBeVisible({ timeout: 500 })
  }).toPass({ timeout: 40_000 })
}

for (const recording of complete) {
  test(`round ${recording.number} reaches the ending that was recorded`, async ({ page }) => {
    const run = runs.find((one: { round: number }) => one.round === recording.number)
    await page.goto(`./#round-${recording.number}`)
    await expect(page.getByText(`with ${recording.model}. Nothing here is live.`)).toBeVisible()
    const plain = recording.choices.plain_fixes
    for (const [index, fix] of recordedFixes(recording).entries()) {
      await skipToDecision(page)
      await expectLabel(page)
      if (index === 0 && run.fix === fix) await page.getByRole('button', { name: 'Approve the fix' }).click()
      else {
        await page.getByText(plain[fix]).click()
        await page.getByRole('button', { name: 'Approve this fix' }).click()
      }
    }
    await expect(async () => {
      if (await skip(page).isVisible()) await skip(page).click({ timeout: 1000 })
      await expect(page.getByRole('heading', { name: 'What was really broken' })).toBeVisible({ timeout: 500 })
    }).toPass({ timeout: 40_000 })
    await expectLabel(page)
    if (run.cause_right !== null) {
      await expect(page.locator('.verdict-word')).toHaveText([run.cause_right, run.fix_right].map(right => (right ? '✓ Right' : '✗ Wrong')))
    }
    // A script did all this, so the page may not say that the visitor did.
    await expect(page.getByText(/\bYou (approved|bought|fixed|chose)\b|\bYour \w+ is\b/)).toHaveCount(0)
  })
}

test('a round plays by itself up to the decision', async ({ page }) => {
  await page.goto('./')
  await expect(page).toHaveTitle(/Break and Fix/)
  await expectLabel(page)
  await page.getByRole('button', { name: 'Watch a recorded round' }).click()
  await expect(page).toHaveURL(/#round-\d$/)
  const title = await heading(page).textContent()
  await expect(heading(page)).not.toHaveText(title!, { timeout: 60_000 })
  await expect(decides(page)).toBeVisible({ timeout: 90_000 })
})

test('a choice that was not recorded is not made up', async ({ page }) => {
  await page.goto(`./#round-${complete[0].number}`)
  await skipToDecision(page)
  await page.getByRole('button', { name: /No, do not run it|Approve nothing/ }).click()
  await expect(page.getByRole('heading', { name: 'That was not recorded' })).toBeVisible()
  await expect(page.getByText('cannot show what it would have done')).toBeVisible()
  await page.getByRole('button', { name: 'Go to the ending' }).click()
  await expect(page.getByRole('heading', { name: 'What was really broken' })).toBeVisible()
  await expect(page.getByText('A script approved')).toBeVisible()
})

for (const { number, problem } of recordings.filter(recording => !recording.frames.length)) {
  test(`round ${number} says why it has no replay`, async ({ page }) => {
    await page.goto(`./#round-${number}`)
    await expect(heading(page)).toHaveText(`Round ${number} has no replay.`)
    await expect(page.getByText(problem)).toBeVisible()
    await expectLabel(page)
  })
}

test('the replay can be paused', async ({ page }) => {
  await page.goto(`./#round-${complete[0].number}`)
  await page.getByRole('button', { name: 'Pause' }).click()
  const clock = page.locator('.clock')
  await expect(clock).toContainText('paused')
  const before = await clock.textContent()
  await page.waitForTimeout(3000)
  expect(await clock.textContent()).toBe(before)
  await page.getByRole('button', { name: 'Go on' }).click()
  await expect(clock).not.toContainText('paused')
})

test('the results show every saved run', async ({ page }) => {
  await page.goto('./#results')
  const count = results.groups.reduce((sum: number, group: { runs: unknown[] }) => sum + group.runs.length, 0)
  await expect(page.locator('.runs tbody tr')).toHaveCount(count + results.locked.runs.length)
  await expect(page.getByRole('heading', { name: 'Version 1, tested without the page' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'A store without a failure' })).toBeVisible()
  await expect(page.getByText('Model: gemini-3.5-flash-lite.')).toBeVisible()
})

test('the locked test comes first and shows the saved numbers', async ({ page }) => {
  const { failures, healthy, misses } = results.locked
  const of = (one: { cause_right: number; runs: number }) => `${one.cause_right} of ${one.runs}`
  await page.goto('./')
  await expect(page.getByText(`${of(failures.agent)} runs`)).toBeVisible()
  await page.goto('./#results')
  await expect(page.getByRole('heading', { level: 2 }).first()).toHaveText('The locked test: five new failures')
  const row = (name: string) => page.locator('.versus.main tr', { hasText: name }).locator('td')
  await expect(row('Right reason')).toHaveText([of(failures.agent), of(failures.rules)])
  await expect(row('Right fix')).toHaveText([failures.agent, failures.rules].map(one => `${one.fix_right} of ${one.runs}`))
  await expect(row('Wrong reason with high confidence')).toHaveText([failures.agent, failures.rules].map(one => String(one.cause_wrong_but_sure)))
  await expect(row('nothing is wrong')).toHaveText([of(healthy.agent), of(healthy.rules)])
  await expect(page.getByText('The fixed rules did better than the AI.')).toBeVisible()
  await expect(page.getByText(`In ${misses.never_opened} of the ${misses.runs} runs`)).toBeVisible()
  await expect(page.getByText(`${misses.repeats} of its ${misses.checks} checks`)).toBeVisible()
})

test('the game is only mentioned, with a way to run it', async ({ page }) => {
  await page.goto('./')
  await expect(page.getByRole('link', { name: 'How to run it' })).toHaveAttribute('href', 'https://github.com/subbireddyv/break-and-fix#run-it')
  await expect(page.getByText('Think you can beat the AI?')).toHaveCount(0)
})

test('a link in a post has a title, a description and a picture', async ({ page, request }) => {
  await page.goto('./')
  const meta = (name: string) => page.locator(`meta[property="${name}"]`).getAttribute('content')
  expect(await meta('og:title')).toContain('Break and Fix')
  expect(await meta('og:description')).toContain('recorded')
  const picture = await request.get((await meta('og:image'))!.replace('https://subbireddyv.github.io/break-and-fix/', ''))
  expect(picture.headers()['content-type']).toBe('image/png')
  const bytes = await picture.body()
  expect([bytes.readUInt32BE(16), bytes.readUInt32BE(20)]).toEqual([1200, 630])
})

for (const [name, size] of [['computer', COMPUTER], ['phone', PHONE]] as const) {
  test(`nothing is wider than the screen of a ${name}`, async ({ page }) => {
    await page.setViewportSize(size)
    const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)
    await page.goto('./')
    expect(await fits()).toBe(true)
    await page.goto('./#results')
    expect(await fits()).toBe(true)
    await page.goto(`./#round-${complete[0].number}`)
    await skipToDecision(page)
    expect(await fits()).toBe(true)
    await expectLabel(page)
  })
}

test('works with a keyboard and without movement', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('./')
  await page.getByRole('button', { name: 'Watch a recorded round' }).focus()
  await page.keyboard.press('Enter')
  await skip(page).focus()
  await expect(async () => {
    if (await skip(page).isVisible()) { await skip(page).focus(); await page.keyboard.press('Enter') }
    await expect(decides(page)).toBeVisible({ timeout: 500 })
  }).toPass({ timeout: 40_000 })
  await expect(page.locator('.checks')).toHaveCount(0)
})
