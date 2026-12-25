/**
 * Rounds that are lost halfway. The store must be repaired every time. Start the game with SHORT_WAIT=yes:
 *   $env:SHORT_WAIT = 'yes'; docker compose -f compose.yaml -f infra/stand-in.yaml up --build --force-recreate --detach --wait
 */
import { expect, test } from '@playwright/test'
import { compose, open, start, storeStatus, waitForEvidence } from './play'

test.describe.configure({ mode: 'serial' })

// The game stops only orders that it has started itself.
test.beforeAll(() => { compose('exec', '-T', 'controls', 'faults', 'orders', 'stop') })

test('the store is repaired after the game crashes', async ({ browser }) => {
  const [page] = await open(browser)
  await start(page)
  await waitForEvidence(page)
  expect(storeStatus().failure).not.toBeNull()

  compose('exec', '-T', 'game', 'python', '-c',
    "import os, signal, pathlib\nfor p in pathlib.Path('/proc').glob('[0-9]*'):\n  if p.name not in ('1', str(os.getpid())) and b'uvicorn' in (p / 'cmdline').read_bytes(): os.kill(int(p.name), signal.SIGKILL)")

  await expect.poll(() => storeStatus().failure, { timeout: 60_000 }).toBeNull()
  await expect(page.getByText('The last round was interrupted.')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('button', { name: 'Start a round' })).toBeVisible()
  await page.context().close()
})

test('the store is repaired and the orders stop after the page is closed', async ({ browser }) => {
  const [page] = await open(browser)
  await start(page)
  await waitForEvidence(page)
  await page.context().close()
  const closed = Date.now()

  await expect.poll(() => storeStatus().failure, { timeout: 220_000, intervals: [5000] }).toBeNull()
  expect(Date.now() - closed).toBeGreaterThan(170_000)
  await expect.poll(() => storeStatus().orders, { timeout: 30_000 }).toBe('stopped')
})
