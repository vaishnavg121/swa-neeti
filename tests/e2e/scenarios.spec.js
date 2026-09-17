const { test, expect } = require('@playwright/test');
test.describe('Scenarios & Hypotheticals', () => { test.describe.configure({ mode: 'serial' });
  let caseId;
  test.beforeAll(async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('/cases/new');
    await page.waitForSelector('textarea:not([disabled])');
    await page.fill('textarea', 'I had a written agreement with a contractor. They breached the terms.');
    await page.getByRole('button', { name: /Start Analysis/i }).click();
    await page.waitForURL(/.*\/cases\/.+/);
    caseId = page.url().split('/').pop();
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 30000 });
    await context.close();
  });
  test('Hypothetical Scenario overlay', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const composer = page.locator('textarea[placeholder*="follow-up"]');
    if (await composer.count() > 0) {
      await composer.fill('What if there was no written agreement?');
      await page.keyboard.press('Enter');
      await expect(page.locator('.message-response')).toBeVisible({ timeout: 30000 });
    }
  });
});
