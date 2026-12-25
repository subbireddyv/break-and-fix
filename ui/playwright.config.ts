import { defineConfig } from '@playwright/test'

// There is one store and one round at a time, so nothing here can run in parallel.
export default defineConfig({
  testDir: 'tests',
  workers: 1,
  timeout: 15 * 60 * 1000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: { baseURL: 'http://localhost:8080', channel: 'msedge', actionTimeout: 10_000 },
})
