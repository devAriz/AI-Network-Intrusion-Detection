// Walks through documentation/DEMO_SCRIPT.md step by step and checks that the audience
// sees what the script promises. If this test fails, fix the page or the script.
// Needs serve_dashboard.py running on 127.0.0.1:8765 (see playwright.config.js).
import { test, expect } from "@playwright/test";
import { join } from "node:path";
import { PROJECT } from "./cli.js";

test.use({ viewport: { width: 1366, height: 768 } });

test("the 3-minute demo script matches the real dashboard", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  // 0:00 Overview on the classroom demo with the original tree: 4 of 7 (57.1%).
  await page.goto("/#/overview");
  await expect(page.locator("#dataset-select option:checked")).toHaveText("Classroom demo, 3 columns");
  await expect(page.locator("#model-select option:checked")).toHaveText("Decision tree · 3 features");
  const breakdown = page.locator(".breakdown");
  await expect(breakdown.locator(".count.is-suspicious .count-value")).toContainText("4 of 7");
  await expect(breakdown).toContainText("57.1%");

  // 0:25 Reset view exists; selecting c07 shows 0 s, 1,032 sent, 0 received, Suspicious.
  await page.getByRole("button", { name: "Reset view" }).click();
  await page.locator('.cube-stage [role=option][aria-label*="c07"]').click();
  const inspector = page.locator(".inspector");
  await expect(inspector).toContainText("Row 7");
  await expect(inspector).toContainText("1,032");
  await expect(inspector).toContainText("Suspicious");

  // 0:45 The 3-feature forest: 3 of 7, and the note names row 4 as now Normal.
  await page.locator("#model-select").selectOption("rf_3");
  await expect(breakdown.locator(".count.is-suspicious .count-value")).toContainText("3 of 7");
  await expect(page.locator(".change-note")).toContainText("row 4 (c04) is now Normal");

  // 1:05 Analyze CSV: the invalid example is refused with Python's message; no results.
  await page.getByRole("link", { name: /Analyze your CSV/ }).click();
  await page.locator('input[type="file"]').setInputFiles(join(PROJECT, "data", "example_invalid.csv"));
  await expect(page.locator(".analyze-error")).toContainText("Data row 2, column 'bytes_sent' has '-20'");
  await expect(page.locator(".results")).toHaveCount(0);

  // 1:25 The classroom example: 7 records, 4 Suspicious, 3 Normal (the default model again).
  await page.locator("details.examples summary").click();
  await page.locator(".examples-panel button", { hasText: "Classroom demo, 3 columns" }).click();
  const results = page.locator(".results:not(.is-stale)");
  await expect(results.locator(".results-source")).toContainText("example_unlabeled.csv");
  await expect(results.locator(".result-counts .is-suspicious .count-value")).toContainText("4 of 7");
  await expect(results.locator(".result-counts .is-normal .count-value")).toContainText("3 of 7");

  // 1:40 The Alerts tab shows 4; grouping puts rows 2 and 6 together.
  const alertsTab = page.locator('nav a[href="#/alerts"]');
  await expect(alertsTab).toContainText("4");
  await alertsTab.click();
  await page.getByRole("button", { name: "Group by inputs", exact: true }).click();
  await expect(page.locator(".group-rows").filter({ hasText: "2" }).filter({ hasText: "6" })).toHaveCount(1);

  // 2:00 Table + "Nothing received": 3 of 4 alerts; row 7's details.
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await page.getByRole("button", { name: /^Nothing received/ }).click();
  await expect(page.getByText("3 of 4 alerts", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Show details of row 7" }).click();
  await expect(page.locator("#alert-details")).toContainText("1,032");

  // 2:15 Attack Statistics, labelled section: 670 of 1,532; portsweep 450/451; nmap 0/245.
  await page.locator('nav a[href="#/attacks"]').click();
  const main = page.locator("main");
  await expect(main).toContainText("1,532");
  await expect(main.locator(".count-value").filter({ hasText: "670" }).first()).toBeVisible();
  await expect(main.locator("tr", { hasText: "portsweep" }).first()).toContainText("450");
  await expect(main.locator("tr", { hasText: "nmap" }).first()).toContainText("0");

  // 2:35 Model Performance: the default tree 96.0% accuracy, 43.7% recall; baseline 100%.
  await page.locator('nav a[href="#/performance"]').click();
  const clean = page.getByRole("region", { name: "Final model scores" });
  await expect(clean.locator("tr[data-model=ml_compact]")).toContainText("80.54%");
  const treeRow = page.getByRole("region", { name: "Comparison table" })
    .locator("tr", { hasText: "Decision tree · 3 features" });
  await expect(treeRow).toContainText("96.0%");
  await expect(treeRow).toContainText("43.7%");
  await expect(page.locator("tr", { hasText: "Majority baseline" }).first()).toContainText("100.0%");

  expect(errors).toEqual([]);
});
