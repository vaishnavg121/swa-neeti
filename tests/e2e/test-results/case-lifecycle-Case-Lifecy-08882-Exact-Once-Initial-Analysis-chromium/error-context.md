# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: case-lifecycle.spec.js >> Case Lifecycle & Persistence >> Case Creation and Exact-Once Initial Analysis
- Location: case-lifecycle.spec.js:4:3

# Error details

```
Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
Call log:
  - navigating to "http://127.0.0.1:3001/cases/new", waiting until "load"

```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | test.describe('Case Lifecycle & Persistence', () => {
  3  |   let caseId;
  4  |   test('Case Creation and Exact-Once Initial Analysis', async ({ page }) => {
> 5  |     await page.goto('/cases/new');
     |                ^ Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
  6  |     await page.waitForSelector('textarea:not([disabled])');
  7  |     await page.fill('textarea', 'A lender transferred ₹3,00,000 to a borrower. There was a written agreement. Repayment date may be disputed. The borrower claims partial payment.');
  8  |     await page.getByRole('button', { name: /Start Analysis/i }).click();
  9  |     await expect(page).toHaveURL(/.*\/cases\/.+/);
  10 |     caseId = page.url().split('/').pop();
  11 |     expect(caseId).toBeTruthy();
  12 |     await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 15000 });
  13 |   });
  14 |   test('Persistence across refresh', async ({ page }) => {
  15 |     test.skip(!caseId, 'Need caseId');
  16 |     await page.goto('/cases/' + caseId);
  17 |     await page.reload();
  18 |     await expect(page.locator('text=A lender transferred')).toBeVisible();
  19 |     await page.goto('/cases');
  20 |     await page.click('a[href="/cases/' + caseId + '"]');
  21 |     await expect(page.locator('text=A lender transferred')).toBeVisible();
  22 |   });
  23 | });
  24 | 
```