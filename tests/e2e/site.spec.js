const { test, expect } = require("@playwright/test");

test("the homepage explains the product and leads to a case", async ({ page }) => {
  const problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => { if (message.type() === "error") problems.push(message.text()); });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Understand your case. Trace the reasoning.");
  await expect(page.getByText("Illustration with an invented case")).toBeVisible();
  for (const step of ["Describe your case", "Organise the facts", "Identify the legal issues", "Retrieve statutes and judgments", "Evaluate the requirements", "Argue both sides", "Read the assessment", "Keep refining it"]) {
    await expect(page.getByRole("heading", { name: step })).toBeVisible();
  }
  await page.getByRole("button", { name: "Correct a fact" }).click();
  await expect(page.getByText("Recorded. The amount in your case is now")).toBeVisible();
  await page.getByRole("button", { name: "By words" }).click();
  await expect(page.getByText("Finds passages that contain the terms")).toBeVisible();
  await page.getByText("Does it replace a lawyer?").click();
  await expect(page.getByText("It does not give legal advice, and you should not act on it alone")).toBeVisible();
  for (const [link, heading] of [["Privacy", "Privacy"], ["Terms of use", "Terms of use"], ["Disclaimer", "Disclaimer"]]) {
    await page.getByRole("navigation", { name: "Legal and source" }).getByRole("link", { name: link }).click();
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  }
  expect(problems).toEqual([]);
});

test("the homepage fits every screen and works without motion", async ({ browser }) => {
  for (const [width, height] of [[1920, 1080], [1440, 900], [1280, 800], [1024, 768], [768, 1024], [390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height }, reducedMotion: "reduce" });
    await page.goto("/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), `overflow at ${width}`).toBeLessThanOrEqual(0);
    await expect(page.getByText("The repainting charge stays open until the report is seen.")).toHaveCSS("opacity", "1");
    if (width < 768) {
      await page.getByRole("button", { name: "Open menu" }).click();
      await page.locator("#site-menu").getByRole("link", { name: "Technology" }).click();
      await expect(page).toHaveURL(/#technology$/);
    }
    await page.close();
  }
});
