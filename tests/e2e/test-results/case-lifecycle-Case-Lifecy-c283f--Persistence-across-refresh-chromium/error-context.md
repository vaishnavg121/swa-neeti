# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: case-lifecycle.spec.js >> Case Lifecycle & Persistence >> Persistence across refresh
- Location: case-lifecycle.spec.js:14:3

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: locator('text=A lender transferred')
Expected: visible
Timeout: 10000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" locator('text=A lender transferred') with timeout 10000ms
  - waiting for locator('text=A lender transferred')

```

```yaml
- link "Back to Cases":
  - /url: /cases
  - img
  - text: Back to Cases
- heading "Tell Swa.Neeti what happened" [level=1]
- paragraph: Provide the facts as you know them. You can attach documents in the next step.
- textbox "Describe your situation here..."
- button "Start Analysis" [disabled]:
  - text: Start Analysis
  - img
- heading "Or start with an example" [level=3]:
  - img
  - text: Or start with an example
- button "Loan / Recovery I lent my friend ₹3 Lakhs last year in June. We agreed he would pay me back in 6 months, but he hasn't returned it yet. I only have a WhatsApp chat as proof."
- button "Property My landlord is refusing to return my security deposit of ₹50,000 even though I gave the proper 1-month notice before vacating the flat."
- alert
```

# Test source

```ts
  1  | const { test, expect } = require('@playwright/test');
  2  | test.describe('Case Lifecycle & Persistence', () => {
  3  |   let caseId;
  4  |   test('Case Creation and Exact-Once Initial Analysis', async ({ page }) => {
  5  |     await page.goto('/cases/new');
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
> 18 |     await expect(page.locator('text=A lender transferred')).toBeVisible();
     |                                                             ^ Error: expect(locator).toBeVisible() failed
  19 |     await page.goto('/cases');
  20 |     await page.click('a[href="/cases/' + caseId + '"]');
  21 |     await expect(page.locator('text=A lender transferred')).toBeVisible();
  22 |   });
  23 | });
  24 | 
```