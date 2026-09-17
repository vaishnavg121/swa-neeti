const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './',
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
    baseURL: 'http://127.0.0.1:3001',
    trace: 'retain-on-failure',
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command: 'python -m uvicorn app.main:app --port 8000',
      cwd: '../../apps/api',
      url: 'http://127.0.0.1:8000/api/health',
      reuseExistingServer: !process.env.CI,
      env: { SWANEETI_DATA_DIR: 'C:/Users/gvnag/Documents/ChatGPT/Swa.Neeti/e2e_data' }
    },
    {
      command: 'pnpm start --port 3001',
      cwd: '../../apps/web',
      url: 'http://127.0.0.1:3001/',
      reuseExistingServer: !process.env.CI,
      env: { PORT: '3001' }
    }
  ],
});

