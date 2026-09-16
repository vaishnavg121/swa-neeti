# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: test_e2e.spec.js >> Swa.Neeti E2E Browser Acceptance >> 2. Can create a new case and analysis auto-starts
- Location: test_e2e.spec.js:15:3

# Error details

```
Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
Call log:
  - navigating to "http://127.0.0.1:3001/cases/new", waiting until "load"

```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | const uuid = require('crypto').randomUUID;
  3  | const fs = require('fs');
  4  | 
  5  | test.describe('Swa.Neeti E2E Browser Acceptance', () => {
  6  |   let caseId;
  7  | 
  8  |   test('1. Landing page is functional', async ({ page }) => {
  9  |     await page.goto('http://127.0.0.1:3001/');
  10 |     await expect(page.locator('text=Start a Case')).toBeVisible();
  11 |     await page.click('text=Start a Case');
  12 |     await expect(page).toHaveURL(/.*\/cases\/new/);
  13 |   });
  14 | 
  15 |   test('2. Can create a new case and analysis auto-starts', async ({ page }) => {
> 16 |     await page.goto('http://127.0.0.1:3001/cases/new');
     |                ^ Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
  17 |     
  18 |     // Fill out case facts
  19 |     await page.fill('textarea', 'A lender transferred ?3,00,000 to a borrower. There was a written agreement. Repayment date may be disputed. The borrower claims partial payment.');
  20 |     
  21 |     // Click start initial analysis
  22 |     await page.getByRole('button', { name: /Start Analysis/i }).click();
  23 | 
  24 |     // Wait for redirect to case page
  25 |     await expect(page).toHaveURL(/.*\/cases\/.+/);
  26 |     
  27 |     // Verify auto-start: we should see analyzing state
  28 |     await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 15000 });
  29 |     
  30 |     caseId = page.url().split('/').pop();
  31 |     expect(caseId).toBeTruthy();
  32 |   });
  33 | 
  34 |   test('3. Document upload', async ({ page }) => {
  35 |     test.skip(!caseId, 'Need caseId');
  36 |     await page.goto('http://127.0.0.1:3001/cases/' + caseId);
  37 | 
  38 |     const testFilePath = 'test_evidence.txt';
  39 |     fs.writeFileSync(testFilePath, 'This is a test evidence document.');
  40 |     
  41 |     const fileInput = page.locator('input[type="file"]');
  42 |     if (await fileInput.count() > 0) {
  43 |       await fileInput.setInputFiles(testFilePath);
  44 |       await expect(page.locator('text=test_evidence.txt')).toBeVisible({ timeout: 10000 });
  45 |     }
  46 |   });
  47 | 
  48 |   test('4. Chat / Clarification flow', async ({ page }) => {
  49 |     test.skip(!caseId, 'Need caseId');
  50 |     await page.goto('http://127.0.0.1:3001/cases/' + caseId);
  51 |     
  52 |     const composer = page.locator('textarea[placeholder*="follow-up"]');
  53 |     if (await composer.count() > 0) {
  54 |       await composer.fill('Wait, the agreement was actually verbal, not written.');
  55 |       await page.keyboard.press('Enter');
  56 |     }
  57 |   });
  58 | });
  59 | 
```