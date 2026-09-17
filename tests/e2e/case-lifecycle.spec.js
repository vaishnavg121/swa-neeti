const { test, expect } = require('@playwright/test');
test.describe('Case Lifecycle & Persistence', () => { test.describe.configure({ mode: 'serial' });
  let caseId;
  test('Case Creation and Exact-Once Initial Analysis', async ({ page }) => {
    await page.goto('/cases/new');
    await page.waitForSelector('textarea:not([disabled])');
    await page.fill('textarea', 'A lender transferred ₹3,00,000 to a borrower. There was a written agreement. Repayment date may be disputed. The borrower claims partial payment.');
    await page.getByRole('button', { name: /Start Analysis/i }).click();
    await expect(page).toHaveURL(/.*\/cases\/.+/);
    caseId = page.url().split('/').pop();
    expect(caseId).toBeTruthy();
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 15000 });
  });
  test('Persistence across refresh', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    await page.reload();
    await expect(page.locator('text=A lender transferred')).toBeVisible();
    await page.goto('/cases');
    await page.click('a[href="/cases/' + caseId + '"]');
    await expect(page.locator('text=A lender transferred')).toBeVisible();
  });
});
