# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: followups.spec.js >> Follow-ups & Corrections >> Read-only follow-up
- Location: followups.spec.js:16:3

# Error details

```
Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
Call log:
  - navigating to "http://127.0.0.1:3001/cases/new", waiting until "load"

```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | test.describe('Follow-ups & Corrections', () => {
  3  |   let caseId;
  4  |   test.beforeAll(async ({ browser }) => {
  5  |     const context = await browser.newContext();
  6  |     const page = await context.newPage();
> 7  |     await page.goto('/cases/new');
     |                ^ Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
  8  |     await page.waitForSelector('textarea:not([disabled])');
  9  |     await page.fill('textarea', 'I lent my friend ₹3 Lakhs last year in June. We agreed he would pay me back in 6 months.');
  10 |     await page.getByRole('button', { name: /Start Analysis/i }).click();
  11 |     await page.waitForURL(/.*\/cases\/.+/);
  12 |     caseId = page.url().split('/').pop();
  13 |     await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 20000 });
  14 |     await context.close();
  15 |   });
  16 |   test('Read-only follow-up', async ({ page }) => {
  17 |     test.skip(!caseId, 'Need caseId');
  18 |     await page.goto('/cases/' + caseId);
  19 |     const composer = page.locator('textarea[placeholder*="follow-up"]');
  20 |     if (await composer.count() > 0) {
  21 |       await composer.fill('Why does limitation matter here?');
  22 |       await page.keyboard.press('Enter');
  23 |       await expect(page.locator('.message-response')).toBeVisible({ timeout: 15000 });
  24 |     }
  25 |   });
  26 |   test('Fact Assertion', async ({ page }) => {
  27 |     test.skip(!caseId, 'Need caseId');
  28 |     await page.goto('/cases/' + caseId);
  29 |     const composer = page.locator('textarea[placeholder*="follow-up"]');
  30 |     if (await composer.count() > 0) {
  31 |       await composer.fill('I made another ₹20,000 payment on 5 June.');
  32 |       await page.keyboard.press('Enter');
  33 |       await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
  34 |     }
  35 |   });
  36 |   test('Fact Correction', async ({ page }) => {
  37 |     test.skip(!caseId, 'Need caseId');
  38 |     await page.goto('/cases/' + caseId);
  39 |     const composer = page.locator('textarea[placeholder*="follow-up"]');
  40 |     if (await composer.count() > 0) {
  41 |       await composer.fill('Actually, the repayment date was 15 July.');
  42 |       await page.keyboard.press('Enter');
  43 |       await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
  44 |     }
  45 |   });
  46 | });
  47 | 
```