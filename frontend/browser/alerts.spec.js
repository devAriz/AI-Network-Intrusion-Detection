// The Alerts page: layouts, traffic filters, search, the details panel and downloads.
// Needs serve_dashboard.py running on 127.0.0.1:8765 (see playwright.config.js).
import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { cli } from "./cli.js";

async function downloadText(page, button) {
  const [download] = await Promise.all([page.waitForEvent("download"), button.click()]);
  return readFileSync(await download.path(), "utf8");
}

// The CLI's output lines for some data rows (these files have no quoted line breaks).
function cliRows(csv, rows) {
  const lines = csv.toString("utf8").split("\r\n");
  return [lines[0], ...rows.map((row) => lines[row]), ""].join("\r\n");
}

const tableRows = (page) => page.locator(".alert-table tbody tr td:first-child");
const details = (page) => page.locator("#alert-details");

test.beforeEach(async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.errors = errors;
});

test.afterEach(async ({ page }) => {
  expect(page.errors).toEqual([]);
});

test("table, details, traffic filters, search and downloads on the classroom demo", async ({ page }) => {
  const expected = await cli("data/example_unlabeled.csv", "dt_3");
  await page.goto("/#/alerts");
  await page.getByRole("button", { name: /Show alerts for the classroom demo/ }).click();
  await expect(page.locator(".alert-card")).toHaveCount(4);

  // Table: every alert, the first selected, and how many alerts share its inputs.
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await expect(tableRows(page)).toHaveText(["2", "4", "6", "7"]);
  await expect(details(page).locator(".inspector-row")).toHaveText("Row 2");
  await expect(details(page)).toContainText("1 other alert has exactly these inputs: row 6.");
  await expect(details(page).locator(".tag")).toHaveText(["No bytes either way", "Nothing received", "Zero duration"]);
  await page.getByRole("button", { name: "Show details of row 7" }).click();
  await expect(details(page).locator(".inspector-row")).toHaveText("Row 7");
  await expect(details(page)).toContainText("No other alert has exactly these inputs.");
  await expect(details(page)).toContainText("larger upload");
  // Keyboard: the row buttons are reachable and Enter selects.
  await page.getByRole("button", { name: "Show details of row 4" }).focus();
  await page.keyboard.press("Enter");
  await expect(details(page).locator(".inspector-row")).toHaveText("Row 4");
  await details(page).getByRole("button", { name: "Back to row 4" }).click();
  await expect(page.getByRole("button", { name: "Show details of row 4" })).toBeFocused();

  // Filters: counts on each button, all chosen filters must match, an impossible one is disabled.
  const chip = (name) => page.locator(".traffic-filters .chip", { hasText: name });
  await expect(chip("No bytes either way").locator(".chip-count")).toHaveText("2");
  await expect(chip("Nothing received").locator(".chip-count")).toHaveText("3");
  await expect(chip("Zero duration").locator(".chip-count")).toHaveText("3");
  await expect(chip("10,000+ bytes")).toBeDisabled();
  await chip("Nothing received").click();
  await expect(tableRows(page)).toHaveText(["2", "6", "7"]);
  await expect(page.locator(".explorer-count")).toHaveText("3 of 4 alerts, in file order");
  // The selected row 4 is filtered out, so the details move to the first match.
  await expect(details(page).locator(".inspector-row")).toHaveText("Row 2");
  await chip("No bytes either way").click();
  await expect(tableRows(page)).toHaveText(["2", "6"]);
  expect(await downloadText(page, page.getByRole("button", { name: "Download matching alerts" })))
    .toBe(cliRows(expected.csv, [2, 6]));

  // The same filters apply to cards and groups.
  await page.getByRole("button", { name: "Each alert", exact: true }).click();
  await expect(page.locator(".alert-card .alert-row")).toHaveText(["Row 2", "Row 6"]);
  await page.getByRole("button", { name: "Group by inputs", exact: true }).click();
  await expect(page.locator(".alert-card.is-group .alert-row")).toHaveText(["2 alerts with these inputs"]);

  // Search narrows further; Clear removes both search and filters.
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await page.getByRole("searchbox", { name: "Search alerts" }).fill("c06");
  await expect(tableRows(page)).toHaveText(["6"]);
  await page.getByRole("searchbox", { name: "Search alerts" }).fill("c04");
  await expect(page.locator(".empty-line")).toContainText("No alerts match these filters.");
  await page.getByRole("button", { name: "Clear search and filters" }).click();
  await expect(tableRows(page)).toHaveText(["2", "4", "6", "7"]);
  await expect(page.getByRole("searchbox", { name: "Search alerts" })).toHaveValue("");

  // Ordering also applies to the table.
  await page.locator("#alerts-order").selectOption("bytes_sent");
  await expect(tableRows(page)).toHaveText(["7", "2", "4", "6"]);
  expect(await downloadText(page, page.getByRole("button", { name: "Download alerts CSV" })))
    .toBe(cliRows(expected.csv, [2, 4, 6, 7]));
});

test("the 400-record sample: filters add up and the table pages", async ({ page }) => {
  await page.goto("/#/analyze");
  await page.locator("#analyze-model").selectOption("rf_ext");
  await page.locator("details.examples summary").click();
  await page.locator(".examples-panel button", { hasText: "Held-out sample" }).click();
  await expect(page.locator(".results:not(.is-stale) .result-counts .is-suspicious .count-value")).toContainText("25");
  await page.locator('nav a[href="#/alerts"]').click();
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await expect(tableRows(page)).toHaveCount(18);
  await expect(page.locator(".pager")).toContainText("1–18 of 25");
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(tableRows(page)).toHaveCount(7);
  // Each filter's count equals the rows it leaves on its own.
  for (const chip of await page.locator(".traffic-filters .chip:not([disabled])").all()) {
    const n = Number(await chip.locator(".chip-count").innerText());
    await chip.click();
    await expect(page.locator(".explorer-count")).toContainText(`${n} of 25 alerts`);
    await chip.click();
  }
  // The 9-input model's table shows all nine inputs it read.
  await expect(page.locator(".alert-table thead th")).toHaveCount(1 + 1 + 9 + 1);
});

test("a file with no alerts says so, and offers nothing to filter", async ({ page }) => {
  await page.goto("/#/analyze");
  await page.locator('input[type="file"]').setInputFiles({
    name: "quiet.csv", mimeType: "text/csv",
    buffer: Buffer.from("id,duration_seconds,bytes_sent,bytes_received\nq1,0.5,320,1200\nq2,2.5,105,147\n"),
  });
  await expect(page.locator(".results:not(.is-stale) .result-counts .is-suspicious .count-value")).toContainText("0");
  await page.locator('nav a[href="#/alerts"]').click();
  await expect(page.locator(".empty-line")).toContainText("None of the 2 records were flagged");
  await expect(page.locator(".traffic-filters")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Download alerts CSV" })).toBeDisabled();
});

test("the default tree explains a selected alert, by keyboard, and other models say they can't", async ({ page }) => {
  await page.goto("/#/alerts");
  await page.getByRole("button", { name: /Show alerts for the classroom demo/ }).click();
  await page.getByRole("button", { name: "Table", exact: true }).click();
  const why = page.getByRole("region", { name: "Why was this flagged?" });
  await expect(why.locator("li")).toHaveCount(6);
  await expect(why.locator("li").first()).toHaveText("Bytes sent 0 is at most 28.5");
  await expect(why).toContainText("a leaf labelled Suspicious. Of the 48,632 training records that ended there, " +
    "45,449 were Suspicious and 3,183 were Normal.");
  await expect(why).toContainText("It does not prove an attack.");

  await page.getByRole("button", { name: "Show details of row 7" }).focus();
  await page.keyboard.press("Enter");
  await expect(why.locator("li").first()).toHaveText("Bytes sent 1,032 is more than 28.5");

  await page.locator('nav a[href="#/analyze"]').click();
  await page.locator("#analyze-model").selectOption("rf_3");
  await expect(page.locator(".results:not(.is-stale) .result-counts .is-suspicious .count-value")).toContainText("3");
  await page.locator('nav a[href="#/alerts"]').click();
  await expect(why).toContainText("available only for the single decision tree");
  await expect(why.locator("li")).toHaveCount(0);
});
