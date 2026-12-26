/**
 * The main story in a real browser on the real store, with scripted answers instead of the model. Start it like rounds.spec.ts.
 * The failures come in alphabetical order after each start of the game: a stopped reader, failing payments, slow queries.
 */
import { expect, test, type Page } from '@playwright/test'
import { DESKTOP, PHONE, SHOP, heading, open, picture, press, setMode, storeStatus, type Seen } from './play'

test.describe.configure({ mode: 'serial' })
test.afterAll(() => setMode('normal'))

const ROUND = 4 * 60 * 1000

const buy = (page: Page, item: string) => page.getByRole('button', { name: `Buy the ${item}` }).click()
const reachDecision = (page: Page, title: string) => expect(heading(page)).toHaveText(title, { timeout: ROUND })

async function breakTheStore(page: Page) {
  await page.getByRole('button', { name: 'Break the store without buying' }).click()
  await page.getByRole('button', { name: 'Break the store' }).click()
  await expect(heading(page)).toHaveText(/The store breaks|The store is broken/)
}

async function end(page: Page, title: string) {
  await expect(heading(page)).toHaveText(title, { timeout: 90_000 })
  await expect(page.getByRole('heading', { name: 'What was really broken' })).toBeVisible()
  await expect.poll(() => storeStatus().failure, { timeout: 30_000 }).toBeNull()
}

/** Before the end, nothing may come from what the server knows about the failure. */
function expectNoCause(seen: Seen) {
  const everything = [...seen.replies, ...seen.console].join('\n')
  const secrets = ['slow-query', 'payment-errors', '"truth":', '"what_happened":', '"broke_at":', '"cause_right":', '"fix_right":', '"clues":', '"history":']
  expect(everything).toContain('"step":"main-deciding"')
  expect(secrets.filter(secret => everything.includes(secret))).toEqual([])
  // Until the agent answers, not even its guess or the text of a log line is sent.
  const before = seen.replies.filter(reply => /"step":"main-(waiting|broken|investigating)"/.test(reply)).join('\n')
  expect(['"answer":', '"text":', '"explanation":'].filter(word => before.includes(word))).toEqual([])
  expect(seen.console).toEqual([])
}

test('buy, break, buy again, approve the right fix', async ({ browser }) => {
  setMode('normal')
  const [page, seen] = await open(browser, DESKTOP, SHOP)
  await expect(heading(page)).toHaveText('Buy something. Then break the store.')
  await expect(page.getByText('The orders and customers are made up. The failures are real.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Buy the keyboard' })).toBeVisible()
  await picture(page, 'main-1-shop')

  await buy(page, 'keyboard')
  await expect(heading(page)).toHaveText('Your keyboard is confirmed.')
  await expect(page.getByRole('row', { name: /Keyboard, yours Done CONFIRMED/ })).toBeVisible()
  await expect(page.getByText('The picture shows it slower')).toBeVisible()
  await page.waitForTimeout(2500)
  await picture(page, 'main-2-bought')

  await page.getByRole('button', { name: 'Break the store' }).click()
  await expect(heading(page)).toHaveText(/^The store breaks/)
  await picture(page, 'main-3-waiting')
  await expect(heading(page)).toHaveText('The store is broken.', { timeout: 120_000 })
  await picture(page, 'main-4-broken')

  const [other, otherSeen] = await open(browser, DESKTOP, SHOP)
  await expect(heading(other)).toHaveText('Someone else is playing')
  expect(otherSeen.replies.join('\n')).not.toContain('"store":')
  await other.context().close()

  await buy(page, 'monitor')
  await expect(heading(page)).toHaveText('Your monitor is stuck.', { timeout: 30_000 })
  await expect(page.getByRole('row', { name: /Monitor, yours Inventory PENDING/ })).toBeVisible()
  await picture(page, 'main-5-stuck')
  await expect(page.getByText('Where are orders waiting?').or(page.getByText('Does every stop still pick up its orders?')).first()).toBeVisible({ timeout: 60_000 })
  await picture(page, 'main-6-investigating')

  await reachDecision(page, 'The AI suggests a fix.')
  await expect(page.getByText('It says its confidence is high.')).toBeVisible()
  await picture(page, 'main-7-suggestion')
  expect(storeStatus().failure).not.toBeNull()
  expectNoCause(seen)

  await page.getByRole('button', { name: 'Approve the fix' }).click()
  await end(page, 'Fixed. The AI was right.')
  await expect(page.getByText(/Your monitor is confirmed after/)).toBeVisible()
  await expect(page.getByText('✓ Right')).toHaveCount(2)
  await picture(page, 'main-8-end-right')
  await page.getByRole('button', { name: 'Back to the shop' }).click()
  await expect(heading(page)).toHaveText('Buy something. Then break the store.')
  await page.context().close()
})

test('a declined fix, on a phone, only with the keyboard and without movement', async ({ browser }) => {
  const [page, seen] = await open(browser, PHONE, SHOP, 'reduce')
  await press(page, 'Buy the mouse')
  await expect(heading(page)).toHaveText('Your mouse is confirmed.')
  await press(page, 'Break the store')
  await expect(heading(page)).toHaveText('The store is broken.', { timeout: 120_000 })
  await expect(heading(page)).toBeFocused()
  await press(page, 'Buy the keyboard')
  await expect(heading(page)).toHaveText('Your keyboard is stuck.', { timeout: 30_000 })
  await expect(heading(page)).toBeFocused()
  const parcels = () => page.locator('.scene').evaluate(scene => scene.querySelectorAll('path').length)
  expect(await parcels()).toBe(1)

  await reachDecision(page, 'The AI suggests a fix.')
  await expect(heading(page)).toBeFocused()
  await press(page, 'No, do not run it')
  await expect(heading(page)).toHaveText('You said no.')
  await picture(page, 'main-7-declined')
  expect(storeStatus().failure).not.toBeNull()
  expectNoCause(seen)
  await press(page, 'Stop and show what was really broken')
  await end(page, 'You said no. The AI was right.')
  await expect(page.getByText(/Your keyboard is confirmed after .* That is because the page put the store back in order/)).toBeVisible({ timeout: 60_000 })
  await picture(page, 'main-8-end-declined')
  await page.context().close()
})

test('slow queries: the wrong fix of the agent, then a better one', async ({ browser }) => {
  const [page] = await open(browser, DESKTOP, SHOP)
  await breakTheStore(page)
  await expect(heading(page)).toHaveText('The store is broken.', { timeout: 120_000 })
  await buy(page, 'keyboard')
  await reachDecision(page, 'The AI suggests a fix.')
  await page.getByRole('button', { name: 'Approve the fix' }).click()
  await expect(heading(page)).toHaveText('The fix ran.')
  await picture(page, 'main-7-checking')
  await expect(heading(page)).toHaveText('That fix did not help.', { timeout: 60_000 })
  await picture(page, 'main-7-second-try')
  await page.getByRole('radio', { name: 'End the database jobs' }).check()
  await page.getByRole('button', { name: 'Approve this fix' }).click()
  await end(page, 'Fixed, but not by the AI.')
  await expect(page.getByText('✓ Right')).toHaveCount(1)
  await expect(page.getByText('✗ Wrong')).toHaveCount(1)
  await picture(page, 'main-8-end-own-fix')
  await page.context().close()
})

test('a wrong agent, a failed fix, and the order of someone else', async ({ browser }) => {
  setMode('wrong')
  const [page] = await open(browser, DESKTOP, SHOP)
  await breakTheStore(page)
  await page.getByRole('button', { name: 'Buy nothing and follow another order' }).click({ timeout: 120_000 })
  await expect(heading(page)).toHaveText(/^This (keyboard|mouse|monitor) is stuck\.$/, { timeout: 40_000 })
  await expect(page.getByText('You bought nothing, so the page follows the real order of someone else.')).toBeVisible()
  await picture(page, 'main-5-stuck-other-order')
  await reachDecision(page, 'The AI suggests a fix.')
  await page.getByRole('button', { name: 'Approve the fix' }).click()
  await expect(heading(page)).toHaveText('That fix did not help.', { timeout: 60_000 })
  await page.getByRole('button', { name: 'Stop and show what was really broken' }).click()
  await end(page, 'The fix failed. The AI was wrong.')
  await expect(page.getByText('✗ Wrong')).toHaveCount(2)
  await expect(page.getByText('It was wrong, and it had said that its confidence was high.')).toBeVisible()
  await picture(page, 'main-8-end-wrong')
  await page.context().close()
})

for (const [mode, decision, ending] of [
  ['not-sure', 'The AI is not sure.', 'The AI was not sure.'],
  ['quota', 'The AI has reached its free limit.', 'The AI had reached its free limit.'],
] as const) {
  test(`no suggestion: ${mode}`, async ({ browser }) => {
    setMode(mode)
    const [page] = await open(browser, DESKTOP, SHOP)
    await breakTheStore(page)
    await reachDecision(page, decision)
    await picture(page, `main-7-${mode}`)
    await page.getByRole('button', { name: 'Stop and show what was really broken' }).click()
    await end(page, ending)
    await expect(page.getByText('? No answer')).toBeVisible()
    await picture(page, `main-8-end-${mode}`)
    await page.context().close()
  })
}
