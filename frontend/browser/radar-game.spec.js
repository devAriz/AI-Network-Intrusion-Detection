import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.beforeEach(async ({ request }) => {
  const response = await request.get("/api/game/info");
  expect(response.ok()).toBeTruthy();
  test.skip((await response.json()).radarAvailable === false, "Radar model and replay omitted from student ZIP");
});

async function assertAccessible(page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const found = results.violations.map(
    (v) => `${v.id} (${v.impact}): ${v.help}\n  ${v.nodes.slice(0, 4).map((n) => n.target.join(" ")).join("\n  ")}`
  );
  expect(found, found.join("\n")).toEqual([]);
}

test("Attack Radar page streams live flows, controls speed, shows port-scans-only label, and passes a11y", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  await page.goto("/#/radar");
  await expect(page.locator("main .page-title")).toContainText("Attack Radar");
  await expect(page.locator("main")).toContainText(/detects port scans only/i);
  await expect(page.locator(".friday-strip")).toContainText("4,473");

  // Ensure a clean starting state before running replay controls.
  await page.getByRole("button", { name: "Reset" }).click();
  await expect(page.getByTestId("radar-caught")).toHaveText("0");

  // Switch speed to 5x using button and start replay.
  const speed5 = page.getByRole("button", { name: "5x", exact: true });
  await speed5.click();
  await expect(speed5).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: /Start replay/i }).click();
  await expect(page.getByRole("button", { name: /Pause replay/i })).toBeVisible();

  // Wait for judged rows to stream in from the frozen model.
  await expect(page.locator(".stream-table tbody tr").first()).toBeVisible({ timeout: 10000 });

  await page.getByRole("button", { name: /Pause replay/i }).click();
  await expect(page.getByRole("button", { name: /Resume replay/i })).toBeVisible();

  // Check zero horizontal overflow and WCAG 2.2 AA accessibility.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  await assertAccessible(page);

  // Reset replay cleanly for subsequent runs.
  await page.getByRole("button", { name: "Reset" }).click();
  expect(errors).toEqual([]);
});

test("Sneak Past the AI presenter page judges caught, evaded, and too-normal flows and passes a11y", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  await page.goto("/#/game");
  await expect(page.locator("main .page-title")).toContainText("Sneak Past the AI");
  await expect(page.locator(".qr-frame svg")).toBeVisible();

  // Clear leaderboard first so test is deterministic.
  await page.getByRole("button", { name: /Reset board/i }).click();

  // 1. Default Classic Fast Scan -> Caught
  await page.locator("#desktop-game-nickname").fill("FastTester");
  await page.getByRole("button", { name: "Classic Fast Scan" }).click();
  await page.getByRole("button", { name: /Test flow against the AI/i }).click();
  await expect(page.getByTestId("game-verdict")).toContainText("CAUGHT BY THE AI");

  // 2. Slow Stealth Probe -> Snuck Past the AI & appears on leaderboard
  await page.locator("#desktop-game-nickname").fill("StealthAce");
  await page.getByRole("button", { name: "Slow Stealth Probe" }).click();
  await page.getByRole("button", { name: /Test flow against the AI/i }).click();
  await expect(page.getByTestId("game-verdict")).toContainText("SNUCK PAST THE AI");
  await expect(page.getByTestId("game-leaderboard")).toContainText("StealthAce");

  // 3. Normal Web Visit -> Too normal (not ranked)
  await page.locator("#desktop-game-nickname").fill("JustBrowsing");
  await page.getByRole("button", { name: "Normal Web Visit" }).click();
  await page.getByRole("button", { name: /Test flow against the AI/i }).click();
  await expect(page.getByTestId("game-verdict")).toContainText("TOO NORMAL TO COUNT");
  await expect(page.getByTestId("game-leaderboard")).not.toContainText("JustBrowsing");

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  await assertAccessible(page);

  // Clean up leaderboard so we don't leave rate-limit hits or stale rows behind.
  await page.getByRole("button", { name: /Reset board/i }).click();
  expect(errors).toEqual([]);
});

test("Phone-friendly /play join page works cleanly at 390x844 mobile viewport with zero a11y violations", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  await page.goto("/play");
  await expect(page.locator("header h1")).toContainText("Sneak Past the AI");
  // Phone join page must NOT render the desktop multi-tab navigation bar.
  await expect(page.locator("nav.page-links, header nav")).toHaveCount(0);

  await page.locator("#phone-game-nickname").fill("PhoneNinja");
  await page.getByRole("button", { name: "Connect & Abort", exact: true }).click();
  await page.getByRole("button", { name: /Test flow against the AI/i }).click();
  await expect(page.getByTestId("game-verdict")).toContainText("SNUCK PAST THE AI");
  await expect(page.getByTestId("phone-leaderboard")).toContainText("PhoneNinja");

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
  await assertAccessible(page);
  expect(errors).toEqual([]);
});
