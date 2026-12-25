import { test, expect } from "@playwright/test";

test("six dashboard views, browser history, model comparison and project guide", async ({page}) => {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto("/");
  for (const route of ["overview","analyze","alerts","attacks","performance","about"]) {
    const link = page.locator(`nav a[href="#/${route}"]`);
    if (route === "about") {
      // Left out of the menu for the presentation, but its address still works.
      await expect(link).toHaveCount(0);
      await page.goto("/#/about");
    } else {
      await link.click();
      await expect(link).toHaveAttribute("aria-current","page");
    }
    await expect(page.locator("main .page-title")).toBeVisible();
    await expect(page.locator("main")).not.toContainText("Not built");
    if (route === "performance") {
      await expect(page.locator(".matrix")).toContainText("862");
      await page.locator("#inspect-model").selectOption("rf_ext");
      await expect(page.locator(".matrix")).toContainText("807");
      await page.locator("#inspect-model").selectOption("baseline");
      await expect(page.locator(".matrix")).toContainText("23,663");
    }
    if (route === "about") {
      await page.locator("#about-model").selectOption("rf_ext");
      await expect(page.locator(".dictionary dt")).toHaveCount(9);
    }
  }
  await page.goBack();
  await expect(page.locator("#inspect-model")).toHaveValue("baseline");
  await page.reload();
  await expect(page.locator("#inspect-model")).toHaveValue("dt_3");
  expect(errors).toEqual([]);
});

test("missing Radar files hide both tabs and explain direct links", async ({ page }) => {
  await page.route("**/api/game/info", route => route.fulfill({ json: { radarAvailable: false } }));
  for (const path of ["/#/radar", "/#/game", "/play", "/#/play"]) {
    await page.goto(path);
    await expect(page.locator("main")).toContainText("need optional files");
    await expect(page.locator('nav a[href="#/radar"], nav a[href="#/game"]')).toHaveCount(0);
  }
});
