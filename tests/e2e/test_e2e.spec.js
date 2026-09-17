const { test, expect } = require('@playwright/test');
const uuid = require('crypto').randomUUID;
const fs = require('fs');

test.describe('Swa.Neeti E2E Browser Acceptance', () => { test.describe.configure({ mode: 'serial' });
  let caseId;

  test('1. Landing page is functional', async ({ page }) => {
    await page.goto('http://127.0.0.1:3001/');
    await expect(page.locator('text=Start a Case')).toBeVisible();
    await page.click('text=Start a Case');
    await expect(page).toHaveURL(/.*\/cases\/new/);
  });

  test('2. Can create a new case and analysis auto-starts', async ({ page }) => {
    await page.goto('http://127.0.0.1:3001/cases/new');
    
    // Fill out case facts
    await page.fill('textarea', 'A lender transferred ?3,00,000 to a borrower. There was a written agreement. Repayment date may be disputed. The borrower claims partial payment.');
    
    // Click start initial analysis
    await page.getByRole('button', { name: /Start Analysis/i }).click();

    // Wait for redirect to case page
    await expect(page).toHaveURL(/.*\/cases\/.+/);
    
    // Verify auto-start: we should see analyzing state
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 15000 });
    
    caseId = page.url().split('/').pop();
    expect(caseId).toBeTruthy();
  });

  test('3. Document upload renamed', async ({ page }) => {
    // test.skip(!caseId, 'Need caseId');
    await page.goto('http://127.0.0.1:3001/cases/' + caseId);

    const testFilePath = 'test_evidence.txt';
    fs.writeFileSync(testFilePath, 'This is a test evidence document.');
    
    const fileInput = page.getByTestId('composer-file-input');
    if (await fileInput.count() > 0) {
      await fileInput.setInputFiles(testFilePath);
      await expect(page.locator('text=test_evidence.txt')).toBeVisible({ timeout: 10000 });
    }
  });

  test('4. Chat / Clarification flow', async ({ page }) => {
    // test.skip(!caseId, 'Need caseId');
    await page.goto('http://127.0.0.1:3001/cases/' + caseId);
    
    const composer = page.locator('textarea[placeholder*="follow-up"]');
    if (await composer.count() > 0) {
      await composer.fill('Wait, the agreement was actually verbal, not written.');
      await page.keyboard.press('Enter');
    }
  });
});
