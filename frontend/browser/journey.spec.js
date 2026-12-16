// End-to-end journeys through the real page and the real local server. Every download and
// error message is compared with what the command-line program (predict_csv.py) produces.
// Needs serve_dashboard.py running on 127.0.0.1:8765 (see playwright.config.js).
import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cli, MODELS, PROJECT, sentence } from "./cli.js";

const EXAMPLES = [
  { title: "Classroom demo, 3 columns", file: "data/example_unlabeled.csv" },
  { title: "Classroom demo, 9 columns", file: "data/example_extended.csv" },
  { title: "Held-out sample", file: "data/demo_heldout_sample.csv" },
];

function watchErrors(page) {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  return errors;
}

async function downloadBytes(page, button) {
  const [download] = await Promise.all([page.waitForEvent("download"), button.click()]);
  return readFileSync(await download.path());
}

// The CLI's file with only the Suspicious rows (these files have no quoted line breaks).
function onlyFlagged(csv) {
  const lines = csv.toString("utf8").split("\r\n");
  return Buffer.from([lines[0], ...lines.slice(1).filter((l) => l.endsWith(",Suspicious")), ""].join("\r\n"), "utf8");
}

async function waitForResults(page, modelName, fileName) {
  const source = page.locator(".results:not(.is-stale) .results-source").first();
  await expect(source).toContainText(modelName);
  await expect(source).toContainText(fileName);
}

test("upload, switch model, compare models, review alerts, clear", async ({ page }) => {
  const errors = watchErrors(page);
  const [tree, forest] = MODELS;
  const expected = { tree: await cli("data/example_unlabeled.csv", "dt_3"), forest: await cli("data/example_unlabeled.csv", "rf_3") };

  await page.goto("/#/analyze");
  await page.locator('input[type="file"]').setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await waitForResults(page, tree.name, "example_unlabeled.csv");
  await expect(page.locator(".results .result-counts .is-suspicious .count-value")).toContainText("4");
  expect(await downloadBytes(page, page.getByRole("button", { name: "Download CSV with predictions" })))
    .toEqual(expected.tree.csv);
  await expect(page.locator('nav a[href="#/alerts"] .flag-count')).toHaveText("4");

  // The same file with another model: Python labels it again, and the change is explained.
  await page.locator("#analyze-model").selectOption("rf_3");
  await waitForResults(page, forest.name, "example_unlabeled.csv");
  await expect(page.locator(".results .result-counts .is-suspicious .count-value")).toContainText("3");
  await expect(page.locator(".results .change-note")).toContainText("1 of 7 predictions changed: row 4 is now Normal");
  expect(await downloadBytes(page, page.getByRole("button", { name: "Download CSV with predictions" })))
    .toEqual(expected.forest.csv);

  // Attack Statistics describes the current analysis and compares all four models on it.
  await page.locator('nav a[href="#/attacks"]').click();
  const traffic = page.locator("section.traffic");
  await expect(traffic.locator(".results-source")).toContainText(`${forest.name} from example_unlabeled.csv`);
  await expect(traffic.locator(".is-suspicious .count-value")).toContainText("3");
  for (const table of await traffic.locator(".dist-table").all()) {
    const counts = await table.locator("td.num:not(.dist-flags)").allInnerTexts();
    expect(counts.reduce((sum, n) => sum + Number(n), 0)).toBe(7);
  }
  await traffic.getByRole("button", { name: "Compare all four models on this file" }).click();
  await expect(traffic.locator(".compare-summary")).toContainText("disagree on 1 record: row 4");
  const rows = traffic.locator(".compare-table tbody tr");
  await expect(rows.nth(0)).toContainText("4");
  await expect(rows.nth(1)).toContainText("labelled this view");
  await expect(rows.nth(2)).toContainText("Can't read this file: required column 'protocol_type' is missing");
  await traffic.getByRole("button", { name: "Overview example" }).click();
  await expect(traffic.locator(".results-source")).toContainText("the Overview's Classroom demo, 3 columns");

  // Alerts lists the forest's three flags, and its download is the CLI file's flagged rows.
  await page.locator('nav a[href="#/alerts"]').click();
  await expect(page.locator(".alert-card")).toHaveCount(3);
  await expect(page.locator(".alert-card .alert-row")).toHaveText(["Row 2", "Row 6", "Row 7"]);
  expect(await downloadBytes(page, page.getByRole("button", { name: "Download alerts CSV" })))
    .toEqual(onlyFlagged(expected.forest.csv));

  // Clearing the file removes every result that came from it.
  await page.locator('nav a[href="#/analyze"]').click();
  await page.getByRole("button", { name: "Clear file" }).click();
  await expect(page.locator(".results")).toHaveCount(0);
  await expect(page.locator('nav a[href="#/alerts"] .flag-count')).toHaveCount(0);
  await page.locator('nav a[href="#/alerts"]').click();
  await expect(page.getByRole("heading", { name: "No file analyzed yet" })).toBeVisible();
  await page.locator('nav a[href="#/attacks"]').click();
  await expect(page.locator("section.traffic .results-source")).toContainText("(the Overview's");
  await expect(page.locator("section.traffic .segmented")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("every example with every model matches the command line", async ({ page }) => {
  test.setTimeout(600000);
  const errors = watchErrors(page);
  await page.goto("/#/analyze");
  for (const example of EXAMPLES) {
    const fileName = example.file.split("/").pop();
    for (const model of MODELS) {
      const expected = await cli(example.file, model.id);
      await page.locator("#analyze-model").selectOption(model.id);
      await page.locator("details.examples summary").click();
      await page.locator(".examples-panel button", { hasText: example.title }).click();
      if (expected.ok) {
        await waitForResults(page, model.name, fileName);
        const bytes = await downloadBytes(page, page.getByRole("button", { name: "Download CSV with predictions" }));
        expect(bytes, `${fileName} with ${model.id}`).toEqual(expected.csv);
      } else {
        const panel = page.locator(".analyze-error");
        await expect(panel).toContainText(model.name);
        await expect(panel).toContainText(sentence(expected.message));
      }
    }
  }
  expect(errors).toEqual([]);
});

// Files the CLI rejects. The page must show Python's own message and recover afterwards.
const BAD_FILES = {
  "empty.csv": "",
  "header-only.csv": "duration_seconds,bytes_sent,bytes_received\r\n",
  "duplicate.csv": "duration_seconds,bytes_sent,bytes_sent,bytes_received\r\n1,2,3,4\r\n",
  "missing.csv": "duration_seconds,bytes_sent\r\n1,2\r\n",
  "negative.csv": "duration_seconds,bytes_sent,bytes_received\r\n1,-5,3\r\n",
  "letters.csv": "duration_seconds,bytes_sent,bytes_received\r\n1,five,3\r\n",
  "short-row.csv": "duration_seconds,bytes_sent,bytes_received\r\n1,2\r\n",
  "labelled.csv": "duration_seconds,bytes_sent,bytes_received,prediction\r\n1,2,3,Normal\r\n",
  "not-utf8.csv": Buffer.from([0x64, 0x75, 0x72, 0xff, 0x0d, 0x0a]),
};

test("rejected files show Python's message, and a good file recovers", async ({ page }) => {
  // Eleven uploads to the real server and ten command-line runs to compare against: on a
  // busy machine this took close to the usual 3-minute limit, so this one test gets
  // 10 minutes. No check is loosened.
  test.setTimeout(600000);
  const errors = watchErrors(page);
  await page.goto("/#/analyze");
  const input = page.locator('input[type="file"]');
  for (const [name, content] of Object.entries(BAD_FILES)) {
    const buffer = Buffer.isBuffer(content) ? content : Buffer.from(content, "utf8");
    const expected = await cli(buffer, "dt_3");
    expect(expected.ok, name).toBe(false);
    await input.setInputFiles({ name, mimeType: "text/csv", buffer });
    const panel = page.locator(".analyze-error");
    await expect(panel, name).toContainText(sentence(expected.message));
    await expect(page.locator(".results")).toHaveCount(0);
  }
  // A category the 9-feature models never saw in training.
  const extended = readFileSync(join(PROJECT, "data", "example_extended.csv"), "utf8").replace(",http,", ",gopherx,");
  const odd = await cli(Buffer.from(extended, "utf8"), "rf_ext");
  expect(odd.ok).toBe(false);
  await page.locator("#analyze-model").selectOption("rf_ext");
  await input.setInputFiles({ name: "odd-service.csv", mimeType: "text/csv", buffer: Buffer.from(extended, "utf8") });
  await expect(page.locator(".analyze-error")).toContainText(sentence(odd.message));
  // Recovery: the next good file is analyzed normally.
  await page.locator("#analyze-model").selectOption("dt_3");
  await input.setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await waitForResults(page, MODELS[0].name, "example_unlabeled.csv");
  await expect(page.locator(".analyze-error")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("an unreachable server is explained, and Try again works once it answers", async ({ page }) => {
  await page.goto("/#/analyze");
  await page.route("**/api/predict**", (route) => route.abort("connectionrefused"));
  await page.locator('input[type="file"]').setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await expect(page.locator(".analyze-error")).toContainText("The prediction server isn't reachable");
  await page.unroute("**/api/predict**");
  await page.getByRole("button", { name: "Try again" }).click();
  await waitForResults(page, MODELS[0].name, "example_unlabeled.csv");
});

test("a slow answer for an older model never replaces the newer model's results", async ({ page }) => {
  await page.goto("/#/analyze");
  await page.locator('input[type="file"]').setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await waitForResults(page, MODELS[0].name, "example_unlabeled.csv");
  // Hold the forest's answer back, switch on to the tree, then let the forest answer arrive.
  let release;
  let intercepted = 0;
  const held = new Promise((resolve) => { release = resolve; });
  await page.route((url) => url.pathname === "/api/predict" && url.searchParams.get("model") === "rf_3", async (route) => {
    intercepted += 1;
    await held;
    await route.continue();
  });
  await page.locator("#analyze-model").selectOption("rf_3");
  await page.locator("#analyze-model").selectOption("dt_3");
  await waitForResults(page, MODELS[0].name, "example_unlabeled.csv");
  expect(intercepted).toBe(1);
  release();
  await page.waitForTimeout(1500);
  await expect(page.locator(".results:not(.is-stale) .results-source")).toContainText(MODELS[0].name);
  await expect(page.locator(".results .result-counts .is-suspicious .count-value")).toContainText("4");
});

test("each model's template is accepted by Python as it is, and the preview shows the download", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("/#/analyze");
  for (const model of MODELS) {
    await page.locator("#analyze-model").selectOption(model.id);
    const template = await downloadBytes(page, page.getByRole("button", { name: "Download a template" }));
    const expected = await cli(template, model.id);
    expect(expected.ok, `the CLI accepts the ${model.id} template`).toBe(true);
    await page.locator('input[type="file"]').setInputFiles({ name: "template.csv", mimeType: "text/csv", buffer: template });
    await waitForResults(page, model.name, "template.csv");
    expect(await downloadBytes(page, page.getByRole("button", { name: "Download CSV with predictions" }))).toEqual(expected.csv);
    await page.locator(".download-preview summary").click();
    await expect(page.locator(".download-preview pre")).toHaveText(expected.csv.toString("utf8").trimEnd().split("\r\n").join("\n"));
    await page.locator(".download-preview summary").click();
  }
  expect(errors).toEqual([]);
});
