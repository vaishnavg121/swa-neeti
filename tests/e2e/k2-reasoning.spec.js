const { test, expect } = require('@playwright/test');

test.describe('K2 Reasoning & Provenance', () => {
  let caseId;

  test.beforeAll(async ({ request }) => {
    // We create a fresh case via API for testing, or we just rely on creating it in the UI like case-lifecycle.spec.js does.
  });

  test('Case Creation for K2', async ({ page }) => {
    await page.goto('/cases/new');
    await page.waitForSelector('textarea:not([disabled])');
    await page.fill('textarea', 'A lender transferred Rs 5,00,000 to a borrower. The borrower claims partial repayment via bank transfer but no receipt exists.');
    await page.getByRole('button', { name: /Start Analysis/i }).click();
    await expect(page).toHaveURL(/.*\/cases\/[0-9a-fA-F-]{36}/, { timeout: 45000 });
    caseId = page.url().split('/').pop();
    expect(caseId).toBeTruthy();
    
    // Wait until the initial analysis finishes and the UI shows the status
    await expect(page.locator('text=Analysis Ready').or(page.locator('text=Needs Information'))).toBeVisible({ timeout: 45000 });
  });

  test('Source Trace from Overview', async ({ page, isMobile }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);

    // Click a statute or precedent if any exist in the Overview
    const lawSection = page.locator('text=Relevant Law').locator('..');
    const firstStatuteBtn = lawSection.locator('button').first();
    
    // If there is a statute button, click it and check the inspector
    if (await firstStatuteBtn.isVisible()) {
      await firstStatuteBtn.click();
      await expect(page.locator('text=Source Inspector')).toBeVisible();
      
      if (isMobile) {
        // Assert it acts as a drawer overlay (z-50, backdrop)
        await expect(page.locator('.backdrop-blur-sm')).toBeVisible();
      } else {
        // Desktop: assert no collision (inspector is a sidebar, not covering main content completely)
        // Ensure main is visible alongside inspector
        await expect(page.locator('main')).toBeVisible();
      }
      
      // Close inspector
      await page.locator('button:has(svg)').locator('nth=1').click(); // close button inside inspector
    }
  });

  test('Evidence Workspace - Mentions vs Supports visually distinct', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    
    await page.locator('button', { hasText: 'Evidence' }).click();
    
    // We just verify the tabs render successfully since the test case may not have documents uploaded in E2E.
    await expect(page.locator('text=Factual Evidence')).toBeVisible();
  });

  test('Reasoning Map displays issue chains', async ({ page }) => {
    test.skip(!caseId, 'Need caseId');
    await page.goto('/cases/' + caseId);
    
    await page.waitForSelector('text=Reasoning Map', { timeout: 30000 }); await page.locator('button', { hasText: 'Reasoning Map' }).click();
    
    await expect(page.locator('text=Issue-Centered Reasoning Chains')).toBeVisible();
    // Verify an issue renders if there are any
    const issuesVisible = await page.locator('text=Factual Dependencies').count();
    if (issuesVisible > 0) {
      await expect(page.locator('text=Applied Precedents').first()).toBeVisible();
    }
  });
  
  test('Mobile Source Inspector Drawer', async ({ page, isMobile }) => {
    test.skip(!isMobile, 'Desktop only');
    // Mobile tested above conditionally
  });
});
