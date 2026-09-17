const { test, expect } = require('@playwright/test');
test.describe('Follow-ups & Corrections', () => { test.describe.configure({ mode: 'serial' });
  let caseId;
  test.beforeAll(async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('/cases/new');
    await page.waitForSelector('textarea:not([disabled])');
    await page.fill('textarea', 'I lent my friend ₹3 Lakhs last year in June. We agreed he would pay me back in 6 months.');
    await page.getByRole('button', { name: /Start Analysis/i }).click();
    await page.waitForURL(/.*\/cases\/.+/);
    caseId = page.url().split('/').pop();
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 20000 });
    await context.close();
  });
  test('Read-only follow-up', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const composer = page.locator('textarea[placeholder*="follow-up"]');
    if (await composer.count() > 0) {
      await composer.fill('Why does limitation matter here?');
      await page.keyboard.press('Enter');
      await expect(page.locator('.message-response')).toBeVisible({ timeout: 15000 });
    }
  });
  test('Fact Assertion', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const composer = page.locator('textarea[placeholder*="follow-up"]');
    if (await composer.count() > 0) {
      await composer.fill('I made another ₹20,000 payment on 5 June.');
      await page.keyboard.press('Enter');
      await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
    }
  });
  test('Fact Correction', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const composer = page.locator('textarea[placeholder*="follow-up"]');
    if (await composer.count() > 0) {
      await composer.fill('Actually, the repayment date was 15 July.');
      await page.keyboard.press('Enter');
      await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 20000 });
    }
  });
});
