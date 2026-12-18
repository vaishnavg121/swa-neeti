// UI truthfulness under failure, and layout at the supported widths.
const { test, expect } = require('@playwright/test');

const API = process.env.E2E_API_URL || 'http://127.0.0.1:8010';
const cors = { 'Access-Control-Allow-Origin': '*' };
const active = (state, run = state.run) => ({ ...state, status: 'analyzing', run: { ...run, status: 'RUNNING' } });
const event = (run, sequence, title, type = 'facts_extracted') =>
  `id: ${sequence}\nevent: ${type}\ndata: ${JSON.stringify({ type, stage: 'case_intake', title, summary: '', metadata: { run_id: run.run_id }, sequence, timestamp: run.started_at })}\n\n`;
const sendEvents = (route, body) => route.fulfill({ headers: cors, contentType: 'text/event-stream', body });

async function openSection(page, key) {
  const button = page.getByTestId(`section-${key}`);
  if ((await button.getAttribute('aria-expanded')) === 'false') await button.click();
  await expect(button).toHaveAttribute('aria-expanded', 'true');
}

async function createAnalysed(request, intake = 'I lent my friend Rs 2,00,000 by bank transfer in March 2024 under a written agreement and he has not repaid it.') {
  const created = await (await request.post(`${API}/api/cases`, { data: { intake } })).json();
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

test('a dropped stream survives several unavailable status responses and shows interruption', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const base = `${API}/api/cases/${state.case_id}`;
  const running = active(state);
  const interrupted = { ...state, status: 'interrupted', run: { ...running.run, status: 'INTERRUPTED', failure_type: 'PROCESS_RESTART' } };
  let reads = 0;
  let starts = 0;
  await page.route(base, (route) => {
    reads++;
    if (reads === 1) return route.fulfill({ headers: cors, json: { case: running } });
    if (reads < 5) return route.fulfill({ headers: cors, status: 503, json: { detail: 'Temporarily unavailable' } });
    return route.fulfill({ headers: cors, json: { case: interrupted } });
  });
  await page.route(`${base}/analysis/events?*`, (route) => sendEvents(route, event(running.run, 0, 'Validated the facts')));
  await page.route(`${base}/analyze/stream?*`, (route) => { starts++; return route.abort(); });
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByText('Reconnecting to the server…')).toBeVisible();
  await page.getByTestId('followup-input').fill('An unsent draft');
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', 'interrupted', { timeout: 20000 });
  await expect(page.getByText('Research was interrupted while the server restarted. Your case is saved.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Retry analysis' })).toBeVisible();
  await expect(page.getByTestId('followup-input')).toHaveValue('An unsent draft');
  expect(reads).toBe(5);
  expect(starts).toBe(0);
});

test('completion is read from the case API after a terminal event and a failed refresh', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const base = `${API}/api/cases/${state.case_id}`;
  let reads = 0;
  let follows = 0;
  await page.route(base, (route) => {
    reads++;
    if (reads === 1) return route.fulfill({ headers: cors, json: { case: active(state) } });
    if (reads === 2) return route.fulfill({ headers: cors, status: 502 });
    return route.fulfill({ headers: cors, json: { case: state } });
  });
  await page.route(`${base}/analysis/events?*`, (route) => {
    follows++;
    return sendEvents(route, event(state.run, 0, 'Analysis finished', 'analysis_completed'));
  });
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', state.status);
  await expect(page.getByRole('heading', { name: 'Preliminary assessment' })).toBeVisible();
  expect(reads).toBe(3);
  expect(follows).toBe(1);
});

test('committed findings appear while final synthesis is still running', async ({ page, request }) => {
  const state = await createAnalysed(request, 'I paid a security deposit of Rs 60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only Rs 27,000, deducting for repainting and a power bill I say I already paid.');
  const base = `${API}/api/cases/${state.case_id}`;
  const original = state.retrieved_authorities[0];
  expect(original).toBeTruthy();
  const validProposition = 'The retrieved source addresses an element of this claim.';
  const pending = {
    ...active(state),
    reasoning_graph_summary: { ...state.reasoning_graph_summary, valid: true },
    issue_analyses: [{ issue_id: 'issue-test', issue: 'Repayment obligation', authority_support: [
      { proposition: 'Unsupported text from a draft analysis', chunk_ids: ['unknown-source'] },
      { proposition: validProposition, chunk_ids: [original.id] },
    ] }],
  };
  let latest = pending;
  await page.route(base, (route) => route.fulfill({ headers: cors, json: { case: latest } }));
  await page.route(`${base}/analysis/events?*`, (route) => sendEvents(route, event(state.run, 0, 'Checking the findings')));
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', 'analyzing');
  const findings = page.getByTestId('available-findings');
  await expect(findings).toContainText(validProposition);
  await expect(findings.getByRole('button')).toHaveCount(1);
  await expect(page.getByText('Unsupported text from a draft analysis')).toHaveCount(0);
  await expect(page.getByTestId('case-answer')).toHaveCount(0);
  latest = state;
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', state.status);
  await expect(findings).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Preliminary assessment' })).toBeVisible();
});

test('follow-only reconnects use the run cursor, discard duplicate events and reject stale run events', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const base = `${API}/api/cases/${state.case_id}`;
  const first = active(state);
  const next = active(state, { ...state.run, run_id: '00000000-0000-4000-8000-000000000001', started_at: new Date(Date.parse(state.run.started_at) + 1000).toISOString() });
  const cursors = [];
  await page.route(base, (route) => route.fulfill({ headers: cors, json: { case: cursors.length < 2 ? first : next } }));
  await page.route(`${base}/analysis/events?*`, (route) => {
    cursors.push(new URL(route.request().url()).searchParams.get('after'));
    if (cursors.length === 1) return sendEvents(route, event(first.run, 0, 'First run found facts'));
    if (cursors.length === 2) return sendEvents(route, event(first.run, 0, 'Replay should be ignored') + event(first.run, 1, 'First run continued'));
    if (cursors.length === 3) return sendEvents(route, event(first.run, 2, 'Old run should be ignored'));
    return sendEvents(route, event(next.run, 0, 'Replacement run found facts'));
  });
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByTestId('analysis-progress')).toContainText('Replacement run found facts');
  await openSection(page, 'activity');
  await expect(page.getByRole('list', { name: 'Steps' }).getByRole('listitem')).toHaveCount(1);
  await expect(page.getByText(/Replay should be ignored|Old run should be ignored/)).toHaveCount(0);
  expect(cursors.slice(0, 4)).toEqual(['-1', '0', '-1', '-1']);
});

test('recovery waits for Retry-After even if the browser reports it is back online', async ({ page, request }) => {
  const state = await createAnalysed(request);
  const base = `${API}/api/cases/${state.case_id}`;
  let reads = 0;
  await page.clock.install();
  await page.route(base, (route) => ++reads === 1
    ? route.fulfill({ headers: { ...cors, 'Access-Control-Expose-Headers': 'Retry-After', 'Retry-After': '10' }, status: 503 })
    : route.fulfill({ headers: cors, json: { case: state } }));
  await page.goto(`/cases/${state.case_id}`);
  await expect(page.getByRole('button', { name: 'Check connection' })).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await page.clock.fastForward(5000);
  expect(reads).toBe(1);
  await page.clock.fastForward(6000);
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', state.status);
  expect(reads).toBe(2);
});

test('an unconfirmed start is not repeated on refresh', async ({ page, request }) => {
  const response = await request.post(`${API}/api/cases`, { data: { intake: 'My landlord in Pune has kept the security deposit after I returned the keys.' } });
  expect(response.status()).toBe(201);
  const { case_id: caseId } = await response.json();
  let starts = 0;
  await page.route(`${API}/api/cases/${caseId}/analyze/stream?*`, async (route) => {
    starts++;
    await route.abort('connectionreset');
  });
  await page.goto(`/cases/${caseId}`);
  await expect(page.getByRole('button', { name: 'Retry analysis' })).toBeVisible();
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', 'draft');
  await page.reload();
  await expect(page.getByRole('button', { name: 'Start analysis', exact: true })).toBeVisible();
  expect(starts).toBe(1);
});

for (const [width, height] of [[1920, 1080], [1440, 900], [1280, 720], [1024, 768], [768, 1024], [390, 844]]) {
  test(`workspace and library fit a ${width}px viewport`, async ({ page, request }) => {
    const state = await createAnalysed(request);
    await page.setViewportSize({ width, height });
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
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/workspace-${width}x${height}.png` });
  });
}
