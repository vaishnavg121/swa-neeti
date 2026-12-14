const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './',
  // run_e2e.ps1 -Accounts turns sign-in on; the other tests use the app without accounts.
  testMatch: (process.env.SUPABASE_URL || '').trim() ? 'accounts.spec.js' : /(workspace|site|failure-and-layout)\.spec\.js/,
  timeout: 60000,
  expect: {
    timeout: 10000
  },
  fullyParallel: false,
  retries: 0,
  workers: 1,
  reporter: 'list',
  use: {
    actionTimeout: 0,
    baseURL: process.env.E2E_WEB_URL || 'http://127.0.0.1:3011',
    trace: 'retain-on-failure',
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],

});

