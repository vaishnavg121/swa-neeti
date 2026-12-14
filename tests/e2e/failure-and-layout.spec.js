// UI truthfulness under failure, and layout at the supported widths.
const { test, expect } = require('@playwright/test');

const API = process.env.E2E_API_URL || 'http://127.0.0.1:8010';

async function openSection(page, key) {
  const button = page.getByTestId(`section-${key}`);
  if ((await button.getAttribute('aria-expanded')) === 'false') await button.click();
  await expect(button).toHaveAttribute('aria-expanded', 'true');
}

async function createAnalysed(request) {
  const created = await (await request.post(`${API}/api/cases`, { data: { intake: 'I lent my friend Rs 2,00,000 by bank transfer in March 2024 under a written agreement and he has not repaid it.' } })).json();
  await request.post(`${API}/api/cases/${created.case_id}/analyze`);
  for (let i = 0; i < 90; i++) {
    const state = (await (await request.get(`${API}/api/cases/${created.case_id}`)).json()).case;
    if (state.status !== 'analyzing') return state;
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error('analysis did not finish');
}

test('a failed run is never shown as ready and offers a retry', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const failed = { ...state, status: 'failed', run: { ...state.run, status: 'FAILED', failure_type: 'RATE_LIMIT', failure_message: 'The research model is busy (rate limited). Please retry in a minute.' } };
  await page.route(`${API}/api/cases/${state.case_id}`, (route) => route.fulfill({ json: { case: failed } }));
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('case-status')).toHaveText(/Analysis failed/i);
  await expect(page.getByText('Analysis ready')).toHaveCount(0);
  await expect(page.locator('main').getByRole('alert')).toContainText('rate limited');
  await expect(page.getByRole('button', { name: 'Retry analysis' }).first()).toBeVisible();
});

test('an interrupted run says so and keeps the last results', async ({ page, request }) => {
  const state = await createAnalysed(request);
  // A re-run was cut off; the results still come from the earlier finished run.
  const interrupted = { ...state, status: 'interrupted', run: { ...state.run, run_id: '00000000-0000-4000-8000-000000000001', status: 'INTERRUPTED', failure_type: 'PROCESS_RESTART', failure_message: 'The server restarted while the analysis was running.', results_from_run_id: state.run.run_id } };
  await page.route(`${API}/api/cases/${state.case_id}`, (route) => route.fulfill({ json: { case: interrupted } }));
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('case-status')).toHaveText(/Interrupted/i);
  await expect(page.getByText('The results below are from the last analysis that finished.')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Preliminary assessment' })).toBeVisible();
});

test('a half-finished first run is never presented as an assessment', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const cutOff = { ...state, status: 'interrupted', run: { ...state.run, status: 'INTERRUPTED', failure_type: 'PROCESS_RESTART', failure_message: 'The server restarted while the analysis was running.' } };
  await page.route(`${API}/api/cases/${state.case_id}`, (route) => route.fulfill({ json: { case: cutOff } }));
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('case-status')).toHaveText(/Interrupted/i);
  await expect(page.getByRole('heading', { name: 'Preliminary assessment' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Retry analysis' }).first()).toBeVisible();
});

test('a follow-up provider failure is shown honestly, not dropped', async ({ page, request }) => {
  const state = await createAnalysed(request);
  await page.route(`${API}/api/cases/${state.case_id}/followup`, (route) => route.fulfill({ status: 503, json: { detail: 'The research model is unavailable.' } }));
  await page.goto(`/cases/${state.case_id}`);
  await page.getByTestId('followup-input').fill('How strong is my position?');
  await page.getByTestId('followup-send').click();
  await expect(page.locator('main').getByRole('alert')).toBeVisible();
  await expect(page.getByTestId('followup-input')).toHaveValue('How strong is my position?');
});

for (const width of [1920, 1440, 1280, 1024, 768, 390]) {
  test(`workspace and library fit a ${width}px viewport`, async ({ page, request }) => {
    const state = await createAnalysed(request);
    await page.setViewportSize({ width, height: 900 });
    for (const url of ['/cases', `/cases/${state.case_id}`, '/cases/new', '/settings', '/']) {
      await page.goto(url);
      await page.waitForLoadState('networkidle');
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${url} overflows horizontally at ${width}px`).toBeLessThanOrEqual(1);
    }
    await page.goto(`/cases/${state.case_id}`);
    await expect(page.getByTestId('case-status')).toBeVisible();
    await expect(page.getByTestId('followup-input')).toBeVisible();
    await expect(page.getByTestId('section-facts')).toBeVisible();
  });
}
