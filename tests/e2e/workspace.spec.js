// Deterministic end-to-end acceptance for the case workspace.
// Runs against the backend in SWANEETI_E2E_MODE=deterministic (no network inference).
// Every test asserts real behaviour; nothing is conditionally skipped.
const { test, expect } = require('@playwright/test');
const path = require('path');

const API = 'http://127.0.0.1:8000';
const INTAKE = 'I paid a security deposit of Rs 60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only Rs 27,000, deducting for repainting and a power bill I say I already paid.';

async function apiCase(request, caseId) {
  const res = await request.get(`${API}/api/cases/${caseId}`);
  expect(res.ok()).toBeTruthy();
  return (await res.json()).case;
}

async function waitForSettled(page) {
  const status = page.getByTestId('case-status');
  await expect(status).not.toHaveAttribute('data-status', /analyzing|draft/, { timeout: 45000 });
  return status.getAttribute('data-status');
}

async function send(page, text, intentLabel) {
  if (intentLabel) await page.getByRole('radio', { name: intentLabel, exact: true }).click();
  const before = await page.getByTestId('followup-exchange').count();
  await page.getByTestId('followup-input').fill(text);
  await page.getByTestId('followup-send').click();
  await expect(page.getByTestId('followup-exchange')).toHaveCount(before + 1, { timeout: 30000 });
  return page.getByTestId('followup-exchange').last();
}

test.describe.configure({ mode: 'serial' });

let caseId;

test('creating a case starts one analysis and reaches a truthful status', async ({ page, request }) => {
  await page.goto('/cases/new');
  await page.getByLabel('Describe what happened').fill(INTAKE);
  await page.getByRole('button', { name: /Start Analysis/i }).click();
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/, { timeout: 30000 });
  caseId = page.url().split('/').pop();

  const status = await waitForSettled(page);
  expect(['needs_clarification', 'analyzed']).toContain(status);
  await expect(page.getByRole('heading', { name: 'Preliminary assessment' })).toBeVisible();

  const state = await apiCase(request, caseId);
  expect(state.run.status).toBe('COMPLETED');
  expect(state.status).toBe(status);
  // Exactly one run exists for the case.
  const diagnostics = await (await request.get(`${API}/api/cases/${caseId}/analysis/diagnostics`)).json();
  expect(diagnostics.run.run_id).toBe(state.run.run_id);
});

test('refresh and the library show the same persisted state', async ({ page, request }) => {
  const state = await apiCase(request, caseId);
  await page.goto(`/cases/${caseId}`);
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', state.status);
  await page.reload();
  await expect(page.getByTestId('case-status')).toHaveAttribute('data-status', state.status);

  await page.goto('/cases');
  const card = page.locator(`a[href="/cases/${caseId}"]`);
  await expect(card).toBeVisible();
  await expect(card).toContainText(state.status === 'analyzed' ? 'Analysis ready' : 'Needs your input');
  await card.click();
  await page.getByRole('tab', { name: /Facts/ }).click();
  await expect(page.getByTestId('fact-row').first()).toContainText(/60,000|security deposit/i);
});

test('clarifications: a real answer becomes a fact, "I don\'t know" stays unknown', async ({ page, request }) => {
  await page.goto(`/cases/${caseId}`);
  const section = page.getByTestId('clarifications');
  await expect(section).toBeVisible();
  const inputs = section.locator('input');
  expect(await inputs.count()).toBeGreaterThanOrEqual(2);
  const firstQuestion = await section.locator('label').nth(0).innerText();
  const secondQuestion = await section.locator('label').nth(1).innerText();
  await inputs.nth(0).fill('Pune, Maharashtra');
  await section.getByRole('button', { name: "I don't know" }).nth(1).click();
  const before = (await apiCase(request, caseId)).established_facts.length;
  await page.getByTestId('clarify-submit').click();

  await expect(section.getByRole('heading', { name: 'Recorded as unknown' })).toBeVisible();
  await expect(section).toContainText(secondQuestion);
  await expect(page.getByText('Updated since last analysis').first()).toBeVisible();

  const state = await apiCase(request, caseId);
  expect(state.established_facts.length).toBe(before + 1);
  expect(state.established_facts.some((f) => f.origin === 'clarification' && f.statement.includes('Pune'))).toBeTruthy();
  expect(state.established_facts.some((f) => /don't know/i.test(f.statement))).toBeFalsy();
  expect(state.missing_facts.find((q) => q.question === secondQuestion).status).toBe('unknown');
  expect(state.missing_facts.find((q) => q.question === firstQuestion)).toBeUndefined();
});

test('conversation: question, correction, hypothetical and "I don\'t know" each behave correctly', async ({ page, request }) => {
  await page.goto(`/cases/${caseId}`);

  const question = await send(page, 'Which provisions of the Contract Act are relevant to the deposit?');
  await expect(question).toHaveAttribute('data-intent', 'statute_question');
  await expect(question.getByTestId('followup-answer')).not.toBeEmpty();

  const revisionBefore = (await apiCase(request, caseId)).case_revision;
  const correction = await send(page, 'Correction: the deposit was Rs 65,000 not Rs 60,000');
  await expect(correction).toHaveAttribute('data-intent', 'correct_fact');
  await expect(correction).toContainText('Recorded as a correction');
  let state = await apiCase(request, caseId);
  expect(state.case_revision).toBe(revisionBefore + 1);
  const old = state.established_facts.find((f) => f.status === 'superseded');
  expect(old.statement).toContain('60,000');
  expect(state.established_facts.find((f) => f.id === old.superseded_by_fact_id).statement).toContain('65,000');

  const factCount = state.established_facts.length;
  const hypothetical = await send(page, 'What if the landlord says I damaged the walls?');
  await expect(hypothetical).toHaveAttribute('data-intent', 'hypothetical');
  await expect(hypothetical).toContainText('the case record was not changed');
  state = await apiCase(request, caseId);
  expect(state.established_facts.length).toBe(factCount);
  expect(state.case_revision).toBe(revisionBefore + 1);

  const unknown = await send(page, "I don't know");
  await expect(unknown).toHaveAttribute('data-intent', 'unknown_answer');
  state = await apiCase(request, caseId);
  expect(state.established_facts.length).toBe(factCount);

  await page.getByRole('tab', { name: /Facts/ }).click();
  await expect(page.getByTestId('superseded-fact')).toContainText('60,000');

  // The conversation survives a refresh.
  await page.reload();
  await expect(page.getByTestId('followup-exchange')).toHaveCount(4);
});

test('re-running uses the updates and clears the stale marker', async ({ page, request }) => {
  await page.goto(`/cases/${caseId}`);
  const previousRun = (await apiCase(request, caseId)).run.run_id;
  await page.getByTestId('rerun-analysis').click();
  await waitForSettled(page);
  const state = await apiCase(request, caseId);
  expect(state.run.run_id).not.toBe(previousRun);
  expect(state.analysis_stale).toBe(false);
  expect(state.established_facts.some((f) => f.status === 'superseded' && f.statement.includes('60,000'))).toBeTruthy();
  await expect(page.getByText('Updated since last analysis')).toHaveCount(0);
  // The "I don't know" answer is still recorded after the re-run.
  expect(state.missing_facts.some((q) => q.status === 'unknown')).toBeTruthy();
});

test('source inspector shows exact stored text', async ({ page, request }) => {
  const state = await apiCase(request, caseId);
  expect(state.retrieved_authorities.length).toBeGreaterThan(0);
  await page.goto(`/cases/${caseId}`);
  await page.getByRole('tab', { name: /Sources/ }).click();
  const relied = page.getByTestId('source-item');
  if ((await relied.count()) === 0) await page.getByRole('button', { name: /other retrieved source/ }).click();
  await page.getByTestId('source-item').first().click();
  const inspector = page.getByTestId('source-inspector');
  await expect(inspector).toBeVisible();
  const text = await inspector.getByTestId('source-exact-text').innerText();
  expect(state.retrieved_authorities.some((a) => a.exact_text && a.exact_text.trim().startsWith(text.trim().slice(0, 40)))).toBeTruthy();
  await page.keyboard.press('Escape');
  await expect(inspector).toHaveCount(0);
});

test('evidence upload accepts text documents and rejects unsupported files', async ({ page, request }) => {
  await page.goto(`/cases/${caseId}`);
  await page.getByRole('tab', { name: /Evidence/ }).click();
  await page.getByTestId('evidence-upload').setInputFiles(path.join(__dirname, 'test_evidence.txt'));
  await expect(page.locator('main').getByRole('status')).toContainText('test_evidence.txt was added');
  await expect(page.getByText('test_evidence.txt').first()).toBeVisible();
  const docs = await (await request.get(`${API}/api/cases/${caseId}/documents`)).json();
  expect(docs.documents.length).toBe(1);

  await page.getByTestId('evidence-upload').setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: Buffer.from([137, 80, 78, 71]) });
  await expect(page.locator('main').getByRole('alert')).toContainText('Only PDF');
  const after = await (await request.get(`${API}/api/cases/${caseId}/documents`)).json();
  expect(after.documents.length).toBe(1);
});
