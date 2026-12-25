/**
 * Full rounds in a real browser on the real store, with scripted answers instead of the model. Start it like this:
 *   docker compose -f compose.yaml -f infra/stand-in.yaml up --build --force-recreate --detach --wait
 * The failures come in alphabetical order after each start of the game.
 */
import { expect, test } from '@playwright/test'
import { DESKTOP, PHONE, approve, expectNoSecrets, giveAnswer, heading, open, picture, setMode, start, storeStatus, waitForEvidence } from './play'

test.describe.configure({ mode: 'serial' })

test('a stopped reader: reload, a second browser, the right answer and the right fix', async ({ browser }) => {
  setMode('normal')
  const [page, seen] = await open(browser)
  await expect(page.getByText('Stand-in.', { exact: true })).toBeVisible()
  await picture(page, '1-start')
  await start(page)
  await picture(page, '2-getting-ready')
  await waitForEvidence(page)
  await picture(page, '3-metrics')

  await page.getByRole('tab', { name: 'Logs' }).click()
  await page.locator('.toolbar select').first().selectOption('inventory')
  await picture(page, '3-logs')
  await page.getByRole('button', { name: /^Show the trace of/ }).first().click()
  await expect(page.getByText('orders: http post /orders')).toBeVisible()
  await picture(page, '3-traces')

  const [other] = await open(browser)
  await expect(heading(other)).toHaveText('Someone else is playing')
  await other.context().close()

  await page.reload()
  await expect(heading(page)).toHaveText('What broke the store?')
  expect(await page.getByRole('timer').innerText()).not.toMatch(/^5:00/)
  expectNoSecrets(seen)

  await giveAnswer(page, 'consumer-stopped', 'inventory', 'start-inventory-reader')
  await expect(heading(page)).toContainText('A service stopped reading messages from Kafka (inventory)', { timeout: 130_000 })
  await expect(page.getByText('? shown after the repair')).toHaveCount(2)
  await expect(page.getByText('✓ right')).toHaveCount(2)
  await picture(page, '4-compare-and-repair')

  await approve(page, 'Start the Kafka reader')
  await expect(page.getByText('✓ The store recovered.')).toBeVisible({ timeout: 60_000 })
  await picture(page, '4-recovered')
  await page.getByRole('button', { name: 'Show the result' }).click()
  await expect(page.getByRole('heading', { name: 'What really happened' })).toBeVisible()
  // Both are right, and the script is always faster than this test.
  await expect(heading(page)).toHaveText(/The agent wins|You win/)
  await picture(page, '5-result')
  await expect.poll(() => storeStatus().failure).toBeNull()
})

test('failing payments on a phone, only with the keyboard, while the free limit is reached', async ({ browser }) => {
  setMode('quota')
  const [page, seen] = await open(browser, PHONE)
  await picture(page, '1-start')
  const press = async (name: string, role: 'button' | 'link' | 'tab' = 'button') => {
    const target = page.getByRole(role, { name })
    for (let i = 0; i < 80; i++) {
      if (await target.evaluate(element => element === document.activeElement)) break
      await page.keyboard.press('Tab')
    }
    await expect(target).toBeFocused()
    await page.keyboard.press('Enter')
  }
  await press('Start a round')
  await expect(heading(page)).toHaveText('The store is getting ready')
  await expect(heading(page)).toBeFocused()
  await picture(page, '2-getting-ready')
  await waitForEvidence(page)
  await expect(heading(page)).toBeFocused()
  await picture(page, '3-metrics')

  // The first chart is reached with Tab and read with the arrow keys.
  for (let i = 0; i < 20 && !(await page.evaluate(() => document.activeElement?.getAttribute('role') === 'slider')); i++) await page.keyboard.press('Tab')
  const chart = page.locator(':focus')
  const before = await chart.getAttribute('aria-valuetext')
  await page.keyboard.press('ArrowLeft')
  expect(await chart.getAttribute('aria-valuetext')).not.toBe(before)

  await page.getByRole('tab', { name: 'Metrics' }).focus()
  await page.keyboard.press('ArrowRight')
  await expect(page.getByRole('tab', { name: 'Logs' })).toBeFocused()
  await picture(page, '3-logs')
  expectNoSecrets(seen)

  await page.getByLabel('What is the cause?').focus()
  await page.keyboard.type('The payments service fails')
  await page.keyboard.press('Tab')
  await page.keyboard.type('payments')
  await page.keyboard.press('Tab')
  await page.keyboard.type('Set the database')
  await picture(page, '3-answer')
  await press('Give this answer')

  await expect(heading(page)).toContainText('The payments service fails to handle its messages (payments)', { timeout: 130_000 })
  await expect(page.getByText('The free limit of the AI model is used up').first()).toBeVisible()
  await picture(page, '4-compare-and-repair')
  await page.getByRole('radio', { name: 'Set the database permissions' }).focus()
  await page.keyboard.press('Space')
  await press('Continue')
  await expect(page.getByRole('button', { name: 'Approve and run it' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByText('✓ The store recovered.')).toBeVisible({ timeout: 60_000 })
  await press('Show the result')
  await expect(heading(page)).toHaveText('No contest')
  await picture(page, '5-result')
  await expect.poll(() => storeStatus().failure).toBeNull()
  setMode('normal')
})

test('slow queries: the wrong fix of the agent first, then the right one', async ({ browser }) => {
  const [page, seen] = await open(browser, DESKTOP)
  await start(page)
  await waitForEvidence(page)
  await page.getByRole('checkbox', { name: 'Show as tables' }).check()
  await expect(page.getByRole('table').first()).toBeVisible()
  await expect(page.getByRole('figure')).toHaveCount(17)
  expectNoSecrets(seen)

  await giveAnswer(page, 'slow-database-queries', 'inventory', 'end-blocking-sessions')
  await expect(heading(page)).toContainText('The database queries of a service are slow (inventory)', { timeout: 130_000 })
  await expect(page.getByText('✓ right')).toHaveCount(2)
  await approve(page, 'Refresh the database statistics')
  await expect(page.getByText('✗ This did not help')).toBeVisible({ timeout: 60_000 })
  await picture(page, '4-second-try')
  await approve(page, 'End database sessions')
  await expect(page.getByText('✓ The store recovered.')).toBeVisible({ timeout: 90_000 })
  await page.getByRole('button', { name: 'Show the result' }).click()
  await expect(heading(page)).toHaveText('You win')
  await expect(page.getByText('Decided by the right fix')).toBeVisible()
  await picture(page, '5-result-you-win')
  await expect.poll(() => storeStatus().failure).toBeNull()
})
