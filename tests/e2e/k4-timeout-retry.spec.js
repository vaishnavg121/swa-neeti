const { test, expect } = require('@playwright/test');
const { createCase } = require('./api_helper');

test.describe('Timeout and Retry Experience', () => {
  test('failed provider analysis shows error surface and allows retry', async ({ page }) => {
    const intake = `This is a dummy intake with TRIGGER_TIMEOUT ${Date.now()} to simulate a provider error.`;
    const { case_id: caseId } = await createCase(intake);

    await page.goto(`http://127.0.0.1:3001/cases/${caseId}`);

    await expect(page.getByRole('heading', { name: 'Research could not be completed' })).toBeVisible({ timeout: 15000 });
    
    await expect(page.locator('text=Analysis Failed')).toBeVisible();
    await expect(page.locator('text=Analysis Ready')).not.toBeVisible();
    
    const retryBtn = page.locator('button:has-text("Retry analysis")');
    await expect(retryBtn).toBeVisible();
    
    await expect(page.locator('text=0 Facts')).toBeVisible();
    
    await retryBtn.click();
    
    await expect(page.locator('text=Analyzing...')).toBeVisible();
    
    await expect(page.locator('text=Needs Information').or(page.locator('text=Analysis Ready'))).toBeVisible({ timeout: 15000 });
    await expect(page.locator('text=Analysis Failed')).not.toBeVisible();
    await expect(page.getByRole('heading', { name: 'Research could not be completed' })).not.toBeVisible();
    
    expect(page.url()).toContain(`/cases/${caseId}`);
  });
});





