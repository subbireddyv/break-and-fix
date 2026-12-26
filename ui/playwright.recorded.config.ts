import { defineConfig } from '@playwright/test'

// The built public page, served like GitHub Pages does it: only files, below the name of the repository.
export default defineConfig({
  testDir: 'tests-recorded',
  fullyParallel: true,
  timeout: 4 * 60 * 1000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: { baseURL: 'http://localhost:4173/break-and-fix/', channel: 'msedge', actionTimeout: 10_000 },
  webServer: { command: 'npm run preview:recorded', url: 'http://localhost:4173/break-and-fix/', reuseExistingServer: false },
})
