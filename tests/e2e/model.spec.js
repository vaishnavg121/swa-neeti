// The model choice, in Settings and in the message boxes, and what the app shows while the server
// is slow. The key service is replaced here, so no real key or NVIDIA request is involved.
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

const openComposer = async (page, where) => {
  await page.goto(where);
  return page.getByTestId('model-picker');
};
const storage = (page) => page.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
const cors = { 'Access-Control-Allow-Origin': '*' };

async function finishedCase(page) {
  await page.goto('/cases/new');
  await page.getByLabel('Describe what happened').fill(STORY);
  await page.getByRole('button', { name: /Start Analysis/i }).click();
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/, { timeout: 30000 });
  await expect(page.getByTestId('case-status')).not.toHaveAttribute('data-status', /analyzing|draft/, { timeout: 45000 });
}

test('a key can be added where the case is written, and the choice goes with the request and stays', async ({ page }) => {
  const sent = await keyService(page);
  const starts = [];
  page.on('request', (request) => { if (request.method() === 'POST' && request.url().includes('/analyze/stream')) starts.push(new URL(request.url()).searchParams.get('use_own_key')); });
  const picker = await openComposer(page, '/cases/new');
  await expect(picker).toHaveText('Model: Free (Cloudflare)');
  await picker.click();
  await page.getByLabel('My NVIDIA key (faster)').check();
  const panel = page.getByTestId('model-panel');
  await panel.getByLabel('NVIDIA key', { exact: true }).fill(KEY);
  await expect(panel.getByRole('button', { name: 'Save key' })).toBeDisabled(); // consent is required here too
  await panel.getByRole('checkbox', { name: /student project in preview.*not legal advice.*sent to NVIDIA.*my own discretion/ }).check();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/composer-model-picker.png` });
  await panel.getByRole('button', { name: 'Save key' }).click();
  await expect(picker).toHaveText('Model: NVIDIA ••••1234');
  await expect(panel).toHaveCount(0);
  expect(sent).toEqual([['PUT', { api_key: KEY, consent: true }]]);
  expect(await page.content()).not.toContain(KEY);
  expect(await storage(page)).not.toContain('nvapi-');

  await page.getByLabel('Describe what happened').fill(STORY);
  await page.getByRole('button', { name: /Start Analysis/i }).click();
  await expect(page.getByTestId('case-status')).not.toHaveAttribute('data-status', /analyzing|draft/, { timeout: 45000 });
  expect(starts).toEqual(['true']);

  await expect(picker).toHaveText('Model: NVIDIA ••••1234');
  await picker.click();
  await page.getByLabel('Free (Cloudflare)').click(); // the panel closes at once
  await expect(picker).toHaveText('Model: Free (Cloudflare)');
  await page.reload();
  await expect(picker).toHaveText('Model: Free (Cloudflare)'); // although a key is saved
  expect(await page.evaluate(() => localStorage.getItem('swaneeti.local.model'))).toBe('"free"');

  const message = page.waitForRequest((request) => request.method() === 'POST' && request.url().endsWith('/followup'));
  await page.getByTestId('followup-input').fill('What is the strongest argument?');
  await page.getByTestId('followup-send').click();
  expect((await message).postDataJSON().use_own_key).toBe(false);
  await expect(page.getByTestId('followup-model')).toHaveText('Model: free model');
  await expect(page.getByTestId('case-model')).toHaveText('Model: free model');
  await page.getByTestId('rerun-analysis').click();
  await expect.poll(() => starts).toEqual(['true', 'false']);
});

test('a removed key is not remembered by the form', async ({ page }) => {
  await keyService(page);
  await page.goto('/settings');
  for (let round = 0; round < 2; round += 1) {
    await page.getByLabel('Use my own NVIDIA key (faster)').check();
    await expect(page.getByLabel('NVIDIA key', { exact: true })).toHaveValue('');
    await expect(page.getByRole('checkbox')).not.toBeChecked();
    await page.getByLabel('NVIDIA key', { exact: true }).fill(KEY);
    await page.getByRole('checkbox').check();
    await page.getByRole('button', { name: 'Save key' }).click();
    await page.getByRole('button', { name: 'Remove', exact: true }).click();
  }
});

test('the message boxes offer no choice while the server has it off', async ({ page }) => {
  await keyService(page, { off: true });
  await finishedCase(page);
  await expect(page.getByTestId('followup-input')).toBeVisible();
  await expect(page.getByTestId('model-picker')).toHaveCount(0);
  await expect(page.getByTestId('server-waking')).toHaveCount(0);
});

test('the picker fits a phone, also with the form open and the message box docked', async ({ page }) => {
  await keyService(page);
  await finishedCase(page);
  await page.setViewportSize({ width: 390, height: 844 });
  for (const docked of [false, true]) {
    await page.evaluate((down) => (down ? window.scrollTo(0, document.body.scrollHeight) : document.getElementById('composer').scrollIntoView({ block: 'center' })), docked);
    const picker = page.getByTestId('model-picker');
    if ((await picker.getAttribute('aria-expanded')) === 'false') { await picker.click(); await page.getByLabel('My NVIDIA key (faster)').check(); }
    await expect(page.getByTestId('followup-send')).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/composer-phone-${docked ? 'docked' : 'in-place'}.png` });
    await page.keyboard.press('Escape');
  }
});

test('a sleeping server is explained in Settings and in the message box, and Retry recovers', async ({ page }) => {
  let asleep = true;
  await page.route('**/api/me/provider-key', (route) => (asleep ? route.abort('connectionrefused') : route.fulfill({ status: 200, headers: cors, json: null })));
  await page.goto('/settings');
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'Model' })).toBeVisible();
  await expect(main.getByTestId('server-waking')).toContainText('Waking the server… this can take up to a minute on the free plan.');
  asleep = false;
  await main.getByRole('button', { name: 'Retry' }).click();
  await expect(main.getByLabel('Free shared model (Cloudflare), slower.')).toBeChecked();
  await expect(main.getByTestId('server-waking')).toHaveCount(0);

  asleep = true;
  await page.goto('/cases/new');
  await expect(main.getByTestId('server-waking')).toBeVisible();
  asleep = false;
  await main.getByRole('button', { name: 'Retry' }).click();
  await expect(page.getByTestId('model-picker')).toBeVisible();
});

test('coming back to the page or the network asks a sleeping server again at once', async ({ page }) => {
  let asleep = true;
  await page.route('**/api/me/provider-key', (route) => (asleep ? route.abort('connectionrefused') : route.fulfill({ status: 200, headers: cors, json: null })));
  for (const event of ['visibilitychange', 'online']) {
    asleep = true;
    await page.goto('/cases/new');
    await expect(page.getByRole('main').getByTestId('server-waking')).toBeVisible();
    asleep = false;
    await page.evaluate((name) => (name === 'online' ? window : document).dispatchEvent(new Event(name)), event);
    await expect(page.getByTestId('model-picker')).toBeVisible({ timeout: 2000 }); // the next automatic try is 5 s away
  }
});

test('a server that is only slow is explained too', async ({ page }) => {
  await page.route('**/api/me/provider-key', async (route) => { await new Promise((done) => setTimeout(done, 5000)); await route.fulfill({ status: 200, headers: cors, json: null }); });
  await page.goto('/cases/new');
  await expect(page.getByRole('main').getByTestId('server-waking')).toBeVisible({ timeout: 4500 });
  await expect(page.getByTestId('model-picker')).toBeVisible();
});

test('the saved case list is shown at once, then replaced, and holds no case text', async ({ page }) => {
  await finishedCase(page);
  await page.goto('/cases');
  await expect(page.getByTestId('case-card').first()).toBeVisible();
  const kept = JSON.parse(await page.evaluate(() => localStorage.getItem('swaneeti.local.saved.cases')));
  for (const item of kept) expect(Object.keys(item).sort()).toEqual(['archived', 'case_id', 'pinned', 'title', 'updated_at']);

  let mode = 'hold';
  let release;
  const held = new Promise((done) => { release = done; });
  await page.route(/\/api\/cases$/, async (route) => {
    if (mode === 'fail') return route.abort('connectionrefused');
    await held;
    return route.fulfill({ status: 200, headers: cors, json: [{ ...(await fresh), title: 'Fresh from the server' }] });
  });
  const fresh = page.request.get(`${process.env.E2E_API_URL}/api/cases`).then(async (response) => (await response.json())[0]);
  await page.reload();
  await expect(page.getByTestId('case-card')).toHaveCount(kept.length, { timeout: 2000 });
  await expect(page.getByRole('main').getByTestId('updating')).toBeVisible();
  await expect(page.getByText('Not analysed yet')).toHaveCount(0); // an unknown status is not guessed
  release();
  await expect(page.getByTestId('case-card')).toHaveCount(1);
  await expect(page.getByTestId('case-card')).toContainText('Fresh from the server');
  await expect(page.getByTestId('updating')).toHaveCount(0);

  mode = 'fail';
  await page.reload();
  await expect(page.getByRole('complementary').getByTestId('server-waking')).toBeVisible();
  await expect(page.getByRole('complementary').getByRole('link', { name: 'Fresh from the server' })).toBeVisible(); // still usable
});
