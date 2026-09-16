# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: scenarios.spec.js >> Scenarios & Hypotheticals >> Hypothetical Scenario overlay
- Location: scenarios.spec.js:16:3

# Error details

```
Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
Call log:
  - navigating to "http://127.0.0.1:3001/cases/new", waiting until "load"

```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | test.describe('Scenarios & Hypotheticals', () => {
  3  |   let caseId;
  4  |   test.beforeAll(async ({ browser }) => {
  5  |     const context = await browser.newContext();
  6  |     const page = await context.newPage();
> 7  |     await page.goto('/cases/new');
     |                ^ Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:3001/cases/new
  8  |     await page.waitForSelector('textarea:not([disabled])');
  9  |     await page.fill('textarea', 'I had a written agreement with a contractor. They breached the terms.');
  10 |     await page.getByRole('button', { name: /Start Analysis/i }).click();
  11 |     await page.waitForURL(/.*\/cases\/.+/);
  12 |     caseId = page.url().split('/').pop();
  13 |     await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 20000 });
  14 |     await context.close();
  15 |   });
  16 |   test('Hypothetical Scenario overlay', async ({ page }) => {
  17 |     test.skip(!caseId, 'Need caseId');
  18 |     await page.goto('/cases/' + caseId);
  19 |     const composer = page.locator('textarea[placeholder*="follow-up"]');
  20 |     if (await composer.count() > 0) {
  21 |       await composer.fill('What if there was no written agreement?');
  22 |       await page.keyboard.press('Enter');
  23 |       await expect(page.locator('.message-response')).toBeVisible({ timeout: 20000 });
  24 |     }
  25 |   });
  26 | });
  27 | 
```