# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: clarifications.spec.js >> Clarifications & Documents >> Multi-question Clarification & Unknown Path
- Location: clarifications.spec.js:17:3

# Error details

```
Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
Call log:
  - navigating to "http://127.0.0.1:3001/cases/new", waiting until "load"

```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | const fs = require('fs');
  3  | test.describe('Clarifications & Documents', () => {
  4  |   let caseId;
  5  |   test.beforeAll(async ({ browser }) => {
  6  |     const context = await browser.newContext();
  7  |     const page = await context.newPage();
> 8  |     await page.goto('/cases/new');
     |                ^ Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
  9  |     await page.waitForSelector('textarea:not([disabled])');
  10 |     await page.fill('textarea', 'This is a complex real estate dispute. I paid an advance but the builder did not give possession.');
  11 |     await page.getByRole('button', { name: /Start Analysis/i }).click();
  12 |     await page.waitForURL(/.*\/cases\/.+/);
  13 |     caseId = page.url().split('/').pop();
  14 |     await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 20000 });
  15 |     await context.close();
  16 |   });
  17 |   test('Multi-question Clarification & Unknown Path', async ({ page }) => {
  18 |     test.skip(!caseId, 'Need caseId');
  19 |     await page.goto('/cases/' + caseId);
  20 |     const inputs = page.locator('textarea[placeholder*="answer"]');
  21 |     if (await inputs.count() > 0) {
  22 |       await inputs.first().fill("I don't know");
  23 |       await page.getByRole('button', { name: /Submit Answers/i }).click();
  24 |       await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
  25 |     }
  26 |   });
  27 |   test('Document Upload', async ({ page }) => {
  28 |     test.skip(!caseId, 'Need caseId');
  29 |     await page.goto('/cases/' + caseId);
  30 |     const testFilePath = 'test_evidence.txt';
  31 |     fs.writeFileSync(testFilePath, 'This is a test evidence document.');
  32 |     const fileInput = page.locator('input[type="file"]');
  33 |     if (await fileInput.count() > 0) {
  34 |       await fileInput.setInputFiles(testFilePath);
  35 |       await expect(page.locator('text=test_evidence.txt')).toBeVisible({ timeout: 10000 });
  36 |       await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
  37 |     }
  38 |   });
  39 | });
  40 | 
```