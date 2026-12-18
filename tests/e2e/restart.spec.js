// An actual API process restart against PostgreSQL, with the browser and auth fixture left running.
const { test, expect } = require('@playwright/test');
const { spawn, execFile } = require('node:child_process');
const { once } = require('node:events');
const { resolve } = require('node:path');
const { promisify } = require('node:util');
const { setTimeout: delay } = require('node:timers/promises');

const api = process.env.E2E_API_URL;
const cwd = resolve(__dirname, '../../apps/api');
const fixture = resolve(__dirname, 'restart_backend.py');
const python = process.env.E2E_PYTHON;
const childOptions = { cwd, windowsHide: true, env: { ...process.env, PYTHONPATH: cwd } };
const runFixture = promisify(execFile);
const deposit = 'I paid my landlord Rs 60,000 for a security deposit in Pune. He has kept half of it after I moved out and did not give me any receipts.';
const loan = 'I transferred Rs 3,00,000 to a friend in Pune. He repaid Rs 50,000 and is not responding. I have the bank statement and our messages.';

async function signIn(page, name) {
  await page.goto('/sign-in');
  await page.getByRole('button', { name: 'Continue with Google' }).click();
  await page.getByRole('link', { name }).click();
  await expect(page).toHaveURL(/\/cases$/);
  const parts = (await page.context().cookies())
    .filter(({ name: key }) => /^sb-.*-auth-token(\.\d+)?$/.test(key))
    .sort((a, b) => a.name.localeCompare(b.name));
  let value = decodeURIComponent(parts.map(({ value: part }) => part).join(''));
  if (value.startsWith('base64-')) value = Buffer.from(value.slice(7), 'base64url').toString();
  return { Authorization: `Bearer ${JSON.parse(value).access_token}` };
}

async function readCase(request, id, headers) {
  const response = await request.get(`${api}/api/cases/${id}`, { headers });
  expect(response.status()).toBe(200);
  return (await response.json()).case;
}

async function createCase(request, intake, headers) {
  const response = await request.post(`${api}/api/cases`, { data: { intake }, headers });
  expect(response.status()).toBe(201);
  return (await response.json()).case_id;
}

async function kill(child) {
  if (!child || child.exitCode !== null || child.signalCode !== null) return;
  const closed = once(child, 'exit');
  child.kill('SIGKILL');
  await closed;
}

test('keeps liveness during PostgreSQL blocking and recovers across an abrupt process restart', async ({ browser, page, request }, testInfo) => {
  test.setTimeout(155000);
  const healthSamples = [];
  const childLogs = [];
  let worker;
  let lock;
  let secondContext;
  const start = async (seconds) => {
    const transportStarted = performance.now();
    worker = spawn(python, [fixture, 'serve', new URL(api).port, String(seconds)], childOptions);
    worker.stderr.on('data', (data) => childLogs.push(String(data)));
    await expect.poll(async () => {
      if (worker.exitCode !== null) throw new Error(`Backend exited with ${worker.exitCode}`);
      return (await request.get(`${api}/health`, { timeout: 750 }).catch(() => null))?.status();
    }, { timeout: 20000, intervals: [100, 200, 500] }).toBe(200);
    return Math.round(performance.now() - transportStarted);
  };

  try {
    const initialLivenessMs = await start(110);
    secondContext = await browser.newContext({ baseURL: testInfo.project.use.baseURL });
    const otherPage = await secondContext.newPage();
    const [headers, otherHeaders] = await Promise.all([signIn(page, 'Asha Rao'), signIn(otherPage, 'Ravi Menon')]);
    const [caseA, caseB] = await Promise.all([createCase(request, deposit, headers), createCase(request, loan, otherHeaders)]);
    const attachment = await request.post(`${api}/api/cases/${caseA}/documents`, {
      headers: { ...headers, 'x-filename': 'agreement.txt', 'Content-Type': 'text/plain' },
      data: Buffer.from('The owner agrees to refund the security deposit after the tenant moves out.'),
    });
    expect(attachment.status()).toBe(201);

    lock = spawn(python, [fixture, 'lock'], childOptions);
    const [lockMessage] = await once(lock.stdout, 'data');
    expect(String(lockMessage)).toContain('locked');
    const blockedStart = performance.now();
    const delayedCase = createCase(request, loan, headers).then(() => Math.round(performance.now() - blockedStart));
    const firstPage = page.goto(`/cases/${caseA}`);
    const secondPage = otherPage.goto(`/cases/${caseB}`);
    while (performance.now() - blockedStart < 5400) {
      const startMs = performance.now();
      const response = await request.get(`${api}/health`, { timeout: 2000 });
      healthSamples.push(Math.round(performance.now() - startMs));
      expect(response.status()).toBe(200);
      await delay(200);
    }
    expect(Math.max(...healthSamples)).toBeLessThan(1500);
    const runtimeBeforeRestart = await (await request.get(`${api}/health/runtime`)).json();
    const blockedCreateMs = await delayedCase;
    expect(blockedCreateMs).toBeGreaterThan(5000);
    await Promise.all([firstPage, secondPage]);
    await expect.poll(async () => {
      const [a, b] = await Promise.all([readCase(request, caseA, headers), readCase(request, caseB, otherHeaders)]);
      return [a, b].every(({ run, established_facts }) => run?.status === 'RUNNING' && established_facts.length > 0);
    }).toBe(true);
    expect((await request.get(`${api}/api/cases/${caseA}`, { headers: otherHeaders })).status()).toBe(404);
    const prior = await readCase(request, caseA, headers);
    const status = page.getByTestId('case-status');
    await page.reload();
    await expect(status).toHaveAttribute('data-status', 'analyzing');
    await page.getByTestId('followup-input').fill('A draft survives the disconnected stream.');

    let failedStatusReads = 0;
    page.on('requestfailed', (req) => {
      if (req.method() === 'GET' && req.url() === `${api}/api/cases/${caseA}`) failedStatusReads++;
    });
    await kill(worker);
    const killedAt = performance.now();
    await expect.poll(() => failedStatusReads, { timeout: 16000 }).toBeGreaterThanOrEqual(2);
    const restartedLivenessMs = await start(6);
    await expect(status).toHaveAttribute('data-status', 'interrupted', { timeout: 75000 });
    const interruptionVisibleMs = Math.round(performance.now() - killedAt);
    const interrupted = await readCase(request, caseA, headers);
    expect(interrupted.run.run_id).toBe(prior.run.run_id);
    expect(interrupted.established_facts).toEqual(prior.established_facts);
    await expect(page.getByTestId('followup-input')).toHaveValue('A draft survives the disconnected stream.');
    const evidence = page.getByTestId('section-evidence');
    if ((await evidence.getAttribute('aria-expanded')) === 'false') await evidence.click();
    await expect(page.getByTestId('evidence-document')).toContainText('agreement.txt');
    await expect(otherPage.getByTestId('case-status')).toHaveAttribute('data-status', 'interrupted');

    const retry = page.getByRole('button', { name: 'Retry analysis' }).first();
    const browserStart = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/cases/${caseA}/analyze/stream`) && response.request().method() === 'POST');
    await retry.click();
    expect((await browserStart).status()).toBe(200);
    const duplicate = request.post(`${api}/api/cases/${caseA}/analyze/stream`, { headers });
    await expect(page.getByTestId('case-answer')).toBeVisible({ timeout: 30000 });
    expect((await duplicate).status()).toBe(200);
    const finalCase = await readCase(request, caseA, headers);
    expect(finalCase.run.status).toBe('COMPLETED');
    expect(finalCase.run.run_id).not.toBe(prior.run.run_id);
    const finalFacts = finalCase.established_facts.map(({ statement }) => statement);
    expect(new Set(finalFacts).size).toBe(finalFacts.length);
    const { stdout } = await runFixture(python, [fixture, 'ledger', caseA, caseB], childOptions);
    const ledger = JSON.parse(stdout);
    expect(ledger.charges).toBe(1);
    expect(ledger.runs.filter(({ case: id }) => id === caseA).map(({ status: outcome }) => outcome)).toEqual(['INTERRUPTED', 'COMPLETED']);
    expect(ledger.runs.filter(({ case: id }) => id === caseB).map(({ status: outcome }) => outcome)).toEqual(['INTERRUPTED']);
    for (const run of ledger.runs) {
      expect(run.checkpoint).toBe(true);
      expect(run.sequences.length).toBeGreaterThan(0);
      expect(run.sequences).toEqual([...new Set(run.sequences)].sort((a, b) => a - b));
    }
    await testInfo.attach('restart-measurements', {
      contentType: 'application/json', body: JSON.stringify({ initialLivenessMs, restartedLivenessMs, healthSamples, blockedCreateMs, failedStatusReads, interruptionVisibleMs, maxEventLoopLagMs: runtimeBeforeRestart.event_loop_max_lag_ms }),
    });
  } finally {
    await kill(lock);
    await kill(worker);
    await secondContext?.close();
    await testInfo.attach('backend-diagnostics', { contentType: 'text/plain', body: childLogs.join('') });
  }
});
