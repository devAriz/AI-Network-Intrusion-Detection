// Walks through documentation/DEMO_SCRIPT.md step by step and checks that the audience
// sees what the script promises. If this test fails, fix the page or the script.
// Needs serve_dashboard.py running on 127.0.0.1:8765 (see playwright.config.js).
import { test, expect } from "@playwright/test";
import { join } from "node:path";
import { PROJECT } from "./cli.js";

test.use({ viewport: { width: 1366, height: 768 } });

// The page must load without script errors in every part of the demo.
test.beforeEach(async ({ page }) => {
  page.errors = [];
  page.on("pageerror", (e) => page.errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") page.errors.push(m.text()); });
});

test.afterEach(async ({ page }) => {
  expect(page.errors).toEqual([]);
});

const flagged = (area) => area.locator(".count.is-suspicious .count-value");

async function chooseExample(page, name) {
  const examples = page.locator("details.examples");
  if (await examples.getAttribute("open") === null) await examples.locator("summary").click();
  await page.locator(".examples-panel button", { hasText: name }).click();
}

test("part 1: the two minutes on the main dashboard", async ({ page }) => {
  // 0:00 Overview on the classroom demo with the original tree: 4 of 7 (57.1%).
  await page.goto("/#/overview");
  await expect(page.locator("#dataset-select option:checked")).toHaveText("Classroom demo, 3 columns");
  await expect(page.locator("#model-select option:checked")).toHaveText("Decision tree · 3 features");
  await expect(flagged(page.locator(".breakdown"))).toContainText("4 of 7");
  await expect(page.locator(".breakdown")).toContainText("57.1%");

  // 0:20 The file with a mistake is refused with Python's message; no results.
  await page.getByRole("link", { name: /Analyze your CSV/ }).click();
  await chooseExample(page, "A file with a mistake");
  await expect(page.locator(".analyze-error")).toContainText("Data row 2, column 'bytes_sent' has '-20'");
  await expect(page.locator(".results")).toHaveCount(0);

  // 0:40 The classroom example: 7 records, 4 Suspicious, 3 Normal.
  await chooseExample(page, "Classroom demo, 3 columns");
  const results = page.locator(".results:not(.is-stale)");
  await expect(results.locator(".results-source")).toContainText("example_unlabeled.csv");
  await expect(results.locator(".result-counts .is-suspicious .count-value")).toContainText("4 of 7");
  await expect(results.locator(".result-counts .is-normal .count-value")).toContainText("3 of 7");

  // 1:00 Alerts, Table, row 7: the tree's real path, its leaf and the warning.
  const alertsTab = page.locator('nav a[href="#/alerts"]');
  await expect(alertsTab).toContainText("4");
  await alertsTab.click();
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await page.getByRole("button", { name: "Show details of row 7" }).click();
  const why = page.getByRole("region", { name: "Why was this flagged?" });
  await expect(why.locator("li")).toHaveCount(6);
  await expect(why.locator("li").first()).toHaveText("Bytes sent 1,032 is more than 28.5");
  await expect(why).toContainText("1,999 were Suspicious and 0 were Normal");
  await expect(why).toContainText("It does not prove an attack.");

  // 1:30 The clean test: the default tree and the 16-input forest.
  await page.locator('nav a[href="#/performance"]').click();
  const clean = page.getByRole("region", { name: "Final model scores" });
  for (const text of ["69.91%", "81.52%", "305"]) {
    await expect(clean.locator("tr[data-model=dt_3]")).toContainText(text);
  }
  for (const text of ["80.54%", "84.66%", "962"]) {
    await expect(clean.locator("tr[data-model=ml_compact]")).toContainText(text);
  }
});

test("part 2: Attack Radar finishes at 5x inside its 60 seconds", async ({ page, request }) => {
  const info = await (await request.get("/api/game/info")).json();
  test.skip(info.radarAvailable === false, "Radar model and replay omitted from student ZIP");

  await page.goto("/#/radar");
  await page.getByRole("button", { name: "Reset" }).click();
  await page.getByRole("button", { name: "5x", exact: true }).click();
  const started = Date.now();
  await page.getByRole("button", { name: "Start replay" }).click();
  await expect(page.locator(".burst-banner")).toContainText("Port-scan burst detected!");
  await expect(page.locator(".radar-timeline")).toContainText("finished");
  expect(Date.now() - started).toBeLessThan(50_000);

  await expect(page.getByTestId("radar-caught")).toHaveText("949");
  await expect(page.getByTestId("radar-missed")).toHaveText("293");
  await expect(page.getByTestId("radar-false-alarms")).toHaveText("0");
  await expect(page.locator(".friday-strip")).toContainText("71.98% recall");
  await expect(page.locator(".friday-strip")).toContainText("47 / 78,901");
  await page.getByRole("button", { name: "Reset" }).click();
});

test("the extra views for questions show what the script promises", async ({ page }) => {
  // Selecting c07 on Overview shows 0 s, 1,032 sent, 0 received, Suspicious.
  await page.goto("/#/overview");
  await page.getByRole("button", { name: "Reset view" }).click();
  await page.locator('.cube-stage [role=option][aria-label*="c07"]').click();
  const inspector = page.locator(".inspector");
  await expect(inspector).toContainText("Row 7");
  await expect(inspector).toContainText("1,032");
  await expect(inspector).toContainText("Suspicious");

  // The 3-feature forest: 3 of 7, and the note names row 4 as now Normal.
  await page.locator("#model-select").selectOption("rf_3");
  await expect(flagged(page.locator(".breakdown"))).toContainText("3 of 7");
  await expect(page.locator(".change-note")).toContainText("row 4 (c04) is now Normal");

  // The mistake file can also be uploaded by hand.
  await page.getByRole("link", { name: /Analyze your CSV/ }).click();
  await page.locator('input[type="file"]').setInputFiles(join(PROJECT, "data", "example_invalid.csv"));
  await expect(page.locator(".analyze-error")).toContainText("Data row 2, column 'bytes_sent' has '-20'");
  await expect(page.locator(".results")).toHaveCount(0);

  // Grouping puts rows 2 and 6 together; "Nothing received" keeps 3 of 4 alerts.
  await chooseExample(page, "Classroom demo, 3 columns");
  await expect(page.locator(".results:not(.is-stale) .result-counts .is-suspicious .count-value")).toContainText("4 of 7");
  await page.locator('nav a[href="#/alerts"]').click();
  await page.getByRole("button", { name: "Group by inputs", exact: true }).click();
  await expect(page.locator(".group-rows").filter({ hasText: "2" }).filter({ hasText: "6" })).toHaveCount(1);
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await page.getByRole("button", { name: /^Nothing received/ }).click();
  await expect(page.getByText("3 of 4 alerts", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Show details of row 7" }).click();
  await expect(page.locator("#alert-details")).toContainText("1,032");

  // Attack Statistics, labelled section: 670 of 1,532; portsweep 450/451; nmap 0/245.
  await page.locator('nav a[href="#/attacks"]').click();
  const main = page.locator("main");
  await expect(main).toContainText("1,532");
  await expect(main.locator(".count-value").filter({ hasText: "670" }).first()).toBeVisible();
  await expect(main.locator("tr", { hasText: "portsweep" }).first()).toContainText("450");
  await expect(main.locator("tr", { hasText: "nmap" }).first()).toContainText("0");

  // The original models: the default tree 96.0% accuracy, 43.7% recall; baseline 100%.
  await page.locator('nav a[href="#/performance"]').click();
  const treeRow = page.getByRole("region", { name: "Comparison table" })
    .locator("tr", { hasText: "Decision tree · 3 features" });
  await expect(treeRow).toContainText("96.0%");
  await expect(treeRow).toContainText("43.7%");
  await expect(page.locator("tr", { hasText: "Majority baseline" }).first()).toContainText("100.0%");
  await expect(page.getByRole("region", { name: "Final model scores" })).toContainText("Not evaluated on KDDTest+");
});
