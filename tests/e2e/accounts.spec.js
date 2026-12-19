// Sign-in, private cases and account deletion in a real browser (run_e2e.ps1 -Accounts).
// Google and Supabase are replaced by fake-supabase.js; the web app and the API are the real ones.
const { test, expect } = require('@playwright/test');

const API = process.env.E2E_API_URL;
const FAKE = process.env.SUPABASE_URL;
const STORY = 'I paid a security deposit of Rs 60,000 to my landlord in Pune. He refuses to return it after I vacated.';

async function choose(page, name) {
  await page.getByRole('button', { name: 'Continue with Google' }).click();
  await page.getByRole('link', { name }).click();
}
async function signIn(page, name) {
  await page.goto('/sign-in');
  await choose(page, name);
  await expect(page).toHaveURL(/\/cases$/);
}
const state = async (request) => (await request.get(`${FAKE}/test/state`)).json();
/** The access token from the session cookie, to call the API directly. */
async function tokenOf(page) {
  const parts = (await page.context().cookies()).filter((c) => /^sb-.*-auth-token(\.\d+)?$/.test(c.name)).sort((a, b) => a.name.localeCompare(b.name));
  const value = decodeURIComponent(parts.map((c) => c.value).join(''));
  return JSON.parse(value.startsWith('base64-') ? Buffer.from(value.slice(7), 'base64url').toString() : value).access_token;
}

test.describe.configure({ mode: 'serial' });
test.beforeEach(async ({ request }) => { await request.post(`${FAKE}/test/lifetime`, { data: { seconds: 3600 } }); });

let caseUrl;

test('private pages ask for sign-in and the public site does not', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('banner').getByRole('link', { name: 'Sign in' })).toBeVisible();
  for (const path of ['/cases', '/settings', '/cases/00000000-0000-4000-8000-000000000000']) {
    await page.goto(path);
    await expect(page).toHaveURL(new RegExp(`/sign-in\\?next=${encodeURIComponent(path)}$`));
  }
  await expect(page.getByLabel('Mobile number')).toHaveCount(process.env.SWANEETI_PHONE_SIGN_IN === 'true' ? 1 : 0);
});

test('cancelled and broken sign-ins explain themselves', async ({ page }) => {
  await page.goto('/sign-in');
  await choose(page, 'Cancel');
  await expect(page.getByRole('status')).toHaveText('Sign-in was cancelled. Nothing was changed.');
  await page.goto('/auth/callback?code=invented&next=//evil.example');
  await expect(page).toHaveURL(/\/sign-in\?reason=expired&next=%2Fcases$/);
  await expect(page.getByRole('status')).toContainText('Please try again');
  await page.goto('/sign-in?next=https://evil.example&reason=<b>x</b>');
  await choose(page, 'Asha Rao');
  await expect(page).toHaveURL(/127\.0\.0\.1:\d+\/cases$/);
});

test('a person signs in with Google, starts a case and adds a document', async ({ page, request }) => {
  await page.goto('/cases/new');
  await choose(page, 'Asha Rao');
  await expect(page).toHaveURL(/\/cases\/new$/); // back to where they were going
  await page.getByLabel('Describe what happened').fill(STORY);
  await page.getByRole('button', { name: /Start Analysis/i }).click();
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/);
  caseUrl = page.url();
  await expect(page.getByTestId('case-status')).not.toHaveAttribute('data-status', /analyzing|draft/, { timeout: 45000 });

  const section = page.getByTestId('section-evidence');
  if ((await section.getAttribute('aria-expanded')) === 'false') await section.click();
  await page.getByTestId('evidence-upload').setInputFiles({ name: 'agreement.txt', mimeType: 'text/plain', buffer: Buffer.from('The deposit of Rs 60,000 shall be refunded within one month of vacating.') });
  await expect(page.getByTestId('evidence-document')).toContainText('agreement.txt');
  expect((await state(request)).files).toHaveLength(1);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download agreement.txt' }).click();
  expect((await download).suggestedFilename()).toBe('agreement.txt');
});

test('another person sees none of it, in the app or through the API', async ({ page, request }) => {
  await signIn(page, 'Ravi Menon');
  await expect(page.getByTestId('case-card')).toHaveCount(0);
  await page.goto(caseUrl);
  await expect(page.getByText('60,000')).toHaveCount(0);
  await expect(page.getByTestId('case-status')).toHaveCount(0);

  const id = caseUrl.split('/').pop();
  const headers = { Authorization: `Bearer ${await tokenOf(page)}` };
  expect((await request.get(`${API}/api/cases`, { headers })).status()).toBe(200);
  for (const [method, path] of [['get', ''], ['delete', ''], ['post', '/analyze/stream'], ['get', '/documents'], ['get', '/evidence']]) {
    expect((await request[method](`${API}/api/cases/${id}${path}`, { headers })).status(), `${method} ${path}`).toBe(404);
    expect((await request[method](`${API}/api/cases/${id}${path}`)).status()).toBe(401);
  }
});

test('signing out closes the session and the case is there after signing in again', async ({ page }) => {
  await signIn(page, 'Asha Rao');
  await expect(page.getByTestId('case-card')).toHaveCount(1);
  await page.goto(caseUrl);
  await page.getByTestId('followup-input').fill('A private draft');
  await page.goto('/settings');
  await page.getByRole('main').getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/127\.0\.0\.1:\d+\/$/);
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('A private draft');
  await page.goBack();
  await expect(page).toHaveURL(/\/sign-in/);
  await signIn(page, 'Asha Rao');
  await page.getByTestId('case-card').getByRole('link').click();
  await expect(page.getByTestId('case-status')).toBeVisible();
});

test('the saved name and cases appear before the server answers, and signing out removes them', async ({ page }) => {
  await signIn(page, 'Asha Rao');
  await expect(page.getByTestId('case-card')).toHaveCount(1);
  await expect(page.getByRole('complementary').getByText('Asha Rao')).toBeVisible();
  const saved = () => page.evaluate(() => Object.entries(localStorage).filter(([key]) => key.includes('.saved.')));
  expect(await saved()).toHaveLength(2);
  expect(JSON.stringify(await saved())).not.toContain('refuses to return');

  let release;
  const held = new Promise((done) => { release = done; });
  await page.route(/\/api\/(cases|account)$/, async (route) => { await held; await route.continue().catch(() => {}); });
  await page.goto('/settings');
  await expect(page.getByRole('complementary').getByText('Asha Rao')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Profile' })).toContainText('asha@example.com');
  await expect(page.getByRole('complementary').getByRole('listitem')).toHaveCount(1);
  // Sign out while both answers are still on their way: they must not be saved afterwards.
  await page.getByRole('main').getByRole('button', { name: 'Sign out' }).click();
  release();
  await expect(page).toHaveURL(/127\.0\.0\.1:\d+\/$/);
  expect(await saved()).toEqual([]);
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('an expired access token is renewed, and an ended session returns to sign-in', async ({ page, request }) => {
  await request.post(`${FAKE}/test/lifetime`, { data: { seconds: 2 } });
  await signIn(page, 'Asha Rao');
  const first = await tokenOf(page);
  await page.waitForTimeout(3000);
  await request.post(`${FAKE}/test/lifetime`, { data: { seconds: 3600 } });
  await page.goto('/cases');
  await expect(page.getByTestId('case-card')).toHaveCount(1);
  expect(await tokenOf(page)).not.toBe(first);

  await request.post(`${FAKE}/test/lifetime`, { data: { seconds: 2 } });
  await page.context().clearCookies();
  await signIn(page, 'Asha Rao');
  await request.post(`${FAKE}/test/end-sessions`);
  await page.waitForTimeout(3000);
  await page.goto(caseUrl);
  await expect(page).toHaveURL(/\/sign-in\?/);
});

test('a case status request rejected by the API retries with a refreshed session', async ({ page }) => {
  await signIn(page, 'Asha Rao');
  const before = await tokenOf(page);
  const url = `${API}/api/cases/${caseUrl.split('/').pop()}`;
  let rejected = false;
  await page.route(url, async (route) => {
    if (!rejected) {
      rejected = true;
      await route.fulfill({ status: 401, headers: { 'Access-Control-Allow-Origin': '*' }, json: { detail: 'Session expired.' } });
      return;
    }
    await route.continue();
  });
  await page.goto(caseUrl);
  await expect(page.getByTestId('case-status')).toBeVisible();
  await expect(page).toHaveURL(caseUrl);
  expect(rejected).toBe(true);
  expect(await tokenOf(page)).not.toBe(before);
});

test('phone sign-in checks the number and the code', async ({ page, request }) => {
  test.skip(process.env.SWANEETI_PHONE_SIGN_IN !== 'true', 'phone sign-in is off');
  await page.goto('/sign-in');
  await page.getByLabel('Mobile number').fill('12345');
  await page.getByRole('button', { name: 'Send a code' }).click();
  await expect(page.locator('#phone-error')).toHaveText('Enter a valid mobile number for India.');
  await page.getByLabel('Mobile number').fill('098765 43210');
  await page.getByRole('button', { name: 'Send a code' }).click();
  await expect(page.getByText('Code sent to +919876543210')).toBeVisible();
  await expect(page.getByRole('button', { name: /New code in/ })).toBeDisabled();
  await page.getByLabel(/Code sent to/).fill('000000');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.locator('#phone-error')).toContainText('wrong or has expired');
  await page.getByLabel(/Code sent to/).fill((await state(request)).messages['+919876543210']);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/cases$/);
  await page.goto('/settings');
  await expect(page.getByText('+919876543210 (verified)')).toBeVisible();
});

test('a person edits their name and deletes the account with everything in it', async ({ page, request }) => {
  await signIn(page, 'Asha Rao');
  await page.goto('/settings');
  await expect(page.getByText('asha@example.com (verified)')).toBeVisible();
  await page.getByLabel('Name').fill('Asha R');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('link', { name: 'Settings' }).first()).toContainText('Asha R');
  const headers = { Authorization: `Bearer ${await tokenOf(page)}` };

  await page.getByRole('button', { name: 'Delete my account' }).click();
  const confirm = page.getByRole('button', { name: 'Delete everything' });
  await expect(confirm).toBeDisabled();
  await page.getByLabel('Type delete to confirm').fill('delete');
  await confirm.click();
  await expect(page.getByRole('status')).toHaveText('Your account and everything in it has been deleted.');
  expect(await page.evaluate(() => Object.keys(localStorage).filter((key) => key.includes('.saved.')))).toEqual([]);
  const after = await state(request);
  expect(after.files).toEqual([]);
  expect(after.users).not.toContain('asha@example.com');
  expect((await request.get(`${API}/api/account`, { headers })).status()).toBe(401);

  await signIn(page, 'Asha Rao'); // a fresh account, not the old one
  await expect(page.getByTestId('case-card')).toHaveCount(0);
});

test('the sign-in page and settings fit every screen', async ({ page }) => {
  for (const [width, height] of [[1920, 1080], [1440, 900], [1024, 768], [768, 1024], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.context().clearCookies();
    await page.goto('/sign-in');
    await expect(page.getByRole('button', { name: 'Continue with Google' })).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/sign-in-${width}.png` });
    await signIn(page, 'Ravi Menon');
    await page.goto('/settings');
    await expect(page.getByText('ravi@example.com (verified)')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/settings-${width}.png`, fullPage: true });
  }
});
