// Settings > Model. The key service is replaced here, so no real key or NVIDIA request is involved.
const { test, expect } = require('@playwright/test');

const KEY = `nvapi-${'x'.repeat(60)}1234`;
const SAVED = { provider: 'nvidia', last4: '1234', consented_at: '2026-12-19T06:00:00Z' };
const STORY = 'I paid a security deposit of Rs 60,000 to my landlord in Pune. He refuses to return it after I vacated.';

/** Answers for /api/me/provider-key, and what the page sent. */
async function keyService(page, { saved = null, refuse = false, off = false } = {}) {
  const sent = [];
  const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*' };
  await page.route('**/api/me/provider-key', async (route) => {
    const request = route.request();
    const method = request.method();
    if (method === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (method !== 'GET') sent.push([method, request.postDataJSON()]);
    if (off) return route.fulfill({ status: 503, headers, json: { detail: { error: 'NOT_ENABLED', message: 'Using your own NVIDIA key is not enabled.' } } });
    if (method === 'PUT' && refuse) return route.fulfill({ status: 422, headers, json: { detail: { error: 'KEY_REFUSED', message: 'NVIDIA did not accept this key.' } } });
    if (method === 'PUT') saved = SAVED;
    if (method === 'DELETE') { saved = null; return route.fulfill({ status: 204, headers }); }
    return route.fulfill({ status: 200, headers, json: saved });
  });
  return sent;
}

test('a person agrees, saves a key, sees only its ending and removes it', async ({ page }) => {
  const sent = await keyService(page);
  await page.goto('/settings');
  await expect(page.getByLabel('Free shared model (Cloudflare), slower.')).toBeChecked();
  await expect(page.getByLabel('NVIDIA key', { exact: true })).toHaveCount(0);
  await page.getByLabel('Use my own NVIDIA key (faster)').check();

  const input = page.getByLabel('NVIDIA key', { exact: true });
  const agree = page.getByRole('checkbox', { name: /student project in preview.*not legal advice.*sent to NVIDIA.*my own discretion/ });
  const save = page.getByRole('button', { name: 'Save key' });
  await expect(input).toHaveAttribute('type', 'password');
  await expect(page.getByRole('link', { name: 'build.nvidia.com' })).toHaveAttribute('href', 'https://build.nvidia.com');
  await input.fill(KEY);
  await expect(agree).not.toBeChecked();
  await expect(save).toBeDisabled();
  await agree.check();
  await save.click();

  await expect(page.getByText('NVIDIA key ending ••••1234')).toBeVisible();
  expect(sent).toEqual([['PUT', { api_key: KEY, consent: true }]]);
  await expect(input).toHaveCount(0);
  expect(await page.content()).not.toContain(KEY);
  expect(await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]))).not.toContain('nvapi-');

  await page.reload();
  await expect(page.getByText('NVIDIA key ending ••••1234')).toBeVisible();
  await page.getByRole('button', { name: 'Remove', exact: true }).click();
  await expect(page.getByLabel('Free shared model (Cloudflare), slower.')).toBeChecked();
  await expect(page.getByText('NVIDIA key ending')).toHaveCount(0);
});

test('a refused key is explained and can be corrected', async ({ page }) => {
  await keyService(page, { refuse: true });
  await page.goto('/settings');
  await page.getByLabel('Use my own NVIDIA key (faster)').check();
  await page.getByLabel('NVIDIA key', { exact: true }).fill(KEY);
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: 'Save key' }).click();
  await expect(page.getByRole('main').getByRole('alert')).toHaveText('NVIDIA did not accept this key.');
  await expect(page.getByRole('button', { name: 'Save key' })).toBeEnabled();
});

test('the option is hidden while the server has it off', async ({ page }) => {
  await keyService(page, { off: true });
  const answered = page.waitForResponse((response) => response.url().endsWith('/api/me/provider-key') && response.request().method() === 'GET');
  await page.goto('/settings');
  await answered;
  await expect(page.getByRole('heading', { name: 'Your cases' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Model' })).toHaveCount(0);
});

test('the model section fits a phone', async ({ page }) => {
  await keyService(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/settings');
  await page.getByLabel('Use my own NVIDIA key (faster)').check();
  await expect(page.getByRole('button', { name: 'Save key' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/model-390.png`, fullPage: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/model-1440.png`, fullPage: true });
});

test('the preview notice is shown before a case is written, and a case says when the key did not work', async ({ page }) => {
  const warning = 'Your NVIDIA key did not work for part of this analysis; the default model was used.';
  await page.goto('/cases/new');
  await expect(page.getByText('This is a student project in preview, for prototyping only.')).toBeVisible();
  await page.getByLabel('Describe what happened').fill(STORY);
  await page.getByRole('button', { name: /Start Analysis/i }).click();
  await expect(page.getByTestId('case-status')).not.toHaveAttribute('data-status', /analyzing|draft/, { timeout: 45000 });
  await expect(page.getByText(warning)).toHaveCount(0);
  await page.route(/\/api\/cases\/[0-9a-f-]{36}$/, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.case.research_warnings = ['One.', 'Two.', 'Three.', 'Four.', warning];
    await route.fulfill({ response, json: body });
  });
  await page.reload();
  await expect(page.getByText(warning)).toBeVisible();
});
