const { test, expect } = require('@playwright/test');
const fs = require('fs');
test.describe('Clarifications & Documents', () => { test.describe.configure({ mode: 'serial' });
  let caseId;
  test.beforeAll(async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto('/cases/new');
    await page.waitForSelector('textarea:not([disabled])');
    await page.fill('textarea', 'This is a complex real estate dispute. I paid an advance but the builder did not give possession.');
    await page.getByRole('button', { name: /Start Analysis/i }).click();
    await page.waitForURL(/.*\/cases\/.+/);
    caseId = page.url().split('/').pop();
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 30000 });
    await context.close();
  });
  test('Multi-question Clarification & Unknown Path', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const inputs = page.locator('textarea[placeholder*="answer"]');
    if (await inputs.count() > 0) {
      await inputs.first().fill("I don't know");
      await page.getByRole('button', { name: /Submit Answers/i }).click();
      await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 30000 });
    }
  });
  test('Document Upload', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    const testFilePath = 'test_evidence.txt';
    fs.writeFileSync(testFilePath, 'This is a test evidence document.');
    const fileInput = page.getByTestId('composer-file-input');
  if (await fileInput.count() > 0) {
    await fileInput.setInputFiles(testFilePath);
      await expect(page.locator('text=test_evidence.txt')).toBeVisible({ timeout: 10000 });
      await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 30000 });
    }
  });
});
