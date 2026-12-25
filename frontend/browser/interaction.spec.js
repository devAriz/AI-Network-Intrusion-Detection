// Run against the built dashboard on 127.0.0.1:8765. Predictions come from the
// Python CLI and historical scores from its saved evaluation, independently of React.
import { test, expect } from "@playwright/test";
import { execFile } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { promisify } from "node:util";
import { MODELS, PROJECT } from "./cli.js";

const sample = join(PROJECT, "data", "demo_heldout_sample.csv");
const evaluation = JSON.parse(readFileSync(join(PROJECT, "artifacts/stage6/evaluation.json"), "utf8"));
const tab = (page, id) => page.locator(`nav a[href="#/${id}"]`);
const button = (page, name) => page.getByRole("button", { name, exact: true });
const count = (n) => n.toLocaleString("en-US");

test.beforeEach(({ page }) => {
  page.errors = [];
  page.on("pageerror", (error) => page.errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") page.errors.push(message.text());
  });
});

test.afterEach(({ page }) => {
  expect(page.errors).toEqual([]);
});

async function download(page, name, filename) {
  const [file] = await Promise.all([page.waitForEvent("download"), button(page, name).click()]);
  expect(file.suggestedFilename()).toBe(filename);
  return readFileSync(await file.path());
}

// Keep the CLI output with the rest of this test's files, including on parallel runs.
async function predictSample(testInfo, model) {
  const python = process.env.NIDS_PYTHON || [".venv312", ".venv"]
    .map((dir) => join(PROJECT, dir, "Scripts", "python.exe")).find(existsSync);
  const output = testInfo.outputPath("sample.csv");
  await promisify(execFile)(python, ["predict_csv.py", sample, output, "--model", model.path],
    { cwd: PROJECT, timeout: 240000 });
  return readFileSync(output);
}

test("drop a CSV, page and search its records, export all and matching CLI rows", async ({ page }, testInfo) => {
  test.setTimeout(360000);
  const forest = MODELS.find((model) => model.id === "rf_ext");
  const expected = await predictSample(testInfo, forest);
  // This particular fixture contains no quoted fields or embedded line breaks.
  const [header, ...records] = expected.toString("utf8").trimEnd().split("\r\n");
  expect(records).toHaveLength(400);
  const flagged = records.filter((line) => line.endsWith(",Suspicious"));
  expect(flagged).toHaveLength(25);
  const tcp = records.filter((line) => line.includes(",tcp,"));
  const tcpFlags = flagged.filter((line) => line.includes(",tcp,"));
  expect(tcp.length).toBeGreaterThan(50);
  expect(tcpFlags).toHaveLength(14);

  await page.goto("/#/analyze");
  await page.locator("#analyze-model").selectOption(forest.id);
  await page.getByRole("region", { name: "Choose a file" }).drop({ files: sample });
  const results = page.locator(".results:not(.is-stale)");
  await expect(results.locator(".results-source")).toContainText(`${forest.name} from demo_heldout_sample.csv`);
  await expect(results.locator(".is-suspicious .count-value")).toHaveText("25 of 400");
  const table = page.getByRole("region", { name: "Prediction results" });
  const ids = table.locator("tbody td:nth-child(3)");
  const inspector = page.locator("#record-inspector");
  const pageIds = (rows, start) => rows.slice(start, start + 25).map((line) => line.split(",")[0]);
  const checkFiltered = async (rows) => {
    const bytes = await download(page, `Download ${rows.length} matching rows`, "demo_heldout_sample_filtered.csv");
    expect(bytes).toEqual(Buffer.from([header, ...rows, ""].join("\r\n")));
  };
  await expect(ids).toHaveText(pageIds(records, 0));
  await expect(button(page, "Previous page")).toBeDisabled();
  await button(page, "Next page").click();
  await expect(table).toBeFocused();
  await expect(ids).toHaveText(pageIds(records, 25));
  await expect(inspector.locator(".inspector-row")).toHaveText("Row 26");
  await button(page, "Inspect row 42").click();
  await expect(inspector.locator(".inspector-id")).toHaveText(records[41].split(",")[0]);
  await expect(inspector.locator(".inspector-class")).toHaveText("Predicted Suspicious");
  await button(page, "Back to row 42").click();
  await expect(button(page, "Inspect row 42")).toBeFocused();
  await button(page, "Previous page").click();
  await expect(ids).toHaveText(pageIds(records, 0));

  const search = page.getByRole("searchbox", { name: "Search records by value or prediction" });
  await search.fill("  TcP  ");
  await button(page, "Next page").click();
  await expect(ids).toHaveText(pageIds(tcp, 25));
  await checkFiltered(tcp); // all matching pages, including those we never opened
  const toggle = button(page, "Show suspicious only");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await expect(ids).toHaveText(pageIds(tcpFlags, 0));
  await expect(results.locator(".prediction")).toHaveText(tcpFlags.map(() => "Suspicious"));
  await checkFiltered(tcpFlags);
  expect(await download(page, "Download CSV with predictions", "demo_heldout_sample_predictions.csv"))
    .toEqual(expected);
  await search.fill("Normal");
  await expect(results.locator(".empty-line")).toHaveText("No records match your search and filters.");
  await expect(inspector).toHaveCount(0);
  await expect(results.locator(".export-matches")).toHaveCount(0);
  await search.clear();
  await expect(ids).toHaveText(pageIds(flagged, 0));
  await checkFiltered(flagged);
  await button(page, "Show all 400 records").click();
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await expect(results.locator(".explorer-count")).toHaveText("Showing all 400 records");
});

// Opens the real file chooser. Once in 54 tests on a busy machine the browser never sent
// the chooser event, and the same test then passed 20 times in a row. So: wait 15 seconds,
// and if nothing arrived click once more. A second click is written on the test report.
async function openChooser(page) {
  const label = page.getByText("Upload a CSV", { exact: true });
  for (let attempt = 1; ; attempt += 1) {
    try {
      const [chooser] = await Promise.all([page.waitForEvent("filechooser", { timeout: 15000 }), label.click()]);
      return chooser;
    } catch (error) {
      if (attempt === 2) throw error;
      test.info().annotations.push({ type: "retry", description: "no file chooser event within 15 s; clicked again" });
    }
  }
}

test("the file chooser works and pending or refreshed results cannot be exported", async ({ page }) => {
  await page.goto("/#/analyze");
  const chooser = await openChooser(page);
  expect(chooser.isMultiple()).toBe(false);
  await chooser.setFiles(sample);
  const alerts = tab(page, "alerts");
  const badge = alerts.locator(".flag-count");
  await expect(badge).toHaveText("17");
  await button(page, "Show suspicious only").click();
  const full = button(page, "Download CSV with predictions");
  const matches = button(page, "Download 17 matching rows");
  await expect(matches).toBeEnabled();

  // Hold one real request until we have visited all three consumers of the results.
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  const url = "**/api/predict?model=rf_ext";
  await page.route(url, async (route) => {
    await pending;
    await route.continue();
  }, { times: 1 });
  try {
    await Promise.all([page.waitForRequest(url), page.locator("#analyze-model").selectOption("rf_ext")]);
    await expect(page.locator(".results.is-stale")).toHaveAttribute("aria-busy", "true");
    await expect(full).toBeDisabled();
    await expect(matches).toBeDisabled();
    await expect(page.getByRole("searchbox")).toBeDisabled();
    await expect(badge).toHaveCount(0);
    await alerts.click();
    await expect(button(page, "Download alerts CSV")).toBeDisabled();
    await tab(page, "attacks").click();
    await expect(page.locator(".traffic .results-source")).toContainText("the Overview's Classroom demo, 3 columns");
    await expect(page.locator(".traffic")).not.toContainText("demo_heldout_sample.csv");
    await expect(button(page, "Current analysis")).toHaveCount(0);
  } finally {
    release();
  }
  await expect(badge).toHaveText("25");
  await expect(page.locator(".traffic .results-source")).toContainText("demo_heldout_sample.csv (your current analysis)");
  await tab(page, "analyze").click();
  await expect(full).toBeEnabled();
  await expect(button(page, "Download 25 matching rows")).toBeEnabled();
  await page.reload();
  await expect(page.locator(".file-status")).toHaveText("No file chosen yet.");
  await expect(page.locator("#analyze-model")).toHaveValue("dt_3");
  await expect(page.locator(".results")).toHaveCount(0);
  await expect(badge).toHaveCount(0);
  await alerts.click();
  await expect(page.getByRole("heading", { name: "No file analyzed yet" })).toBeVisible();
});

test("Overview explains incompatible inputs and offers a working model or file", async ({ page }) => {
  await page.goto("/#/overview");
  const model = page.locator("#model-select");
  const dataset = page.locator("#dataset-select");
  const warning = page.locator(".incompatible");
  const selected = page.locator(".inspector-row");
  const flags = page.locator(".breakdown .is-suspicious .count-value");
  await button(page, "Inspect row 4").click();
  await button(page, "Show suspicious only").click();
  await model.selectOption("rf_3");
  await expect(selected).toHaveText("Row 4");
  await expect(page.locator(".inspector .hidden-note")).toContainText("This record is Normal");
  await expect(button(page, "Inspect row 4")).toHaveCount(0);
  await model.selectOption("dt_ext");
  await expect(warning).toContainText("required column 'protocol_type' is missing");
  await expect(page.locator(".explorer .no-prediction")).toHaveCount(7);
  await expect(page.locator(".workbench")).toHaveCount(0);
  await expect(button(page, "Show suspicious only")).toHaveCount(0);
  await tab(page, "attacks").click();
  await expect(page.locator(".traffic")).toContainText("There is nothing to describe yet");
  await expect(page.locator(".traffic .result-counts")).toHaveCount(0);
  await tab(page, "overview").click();
  await button(page, "Use Random forest, 3 features").click();
  await expect(model).toHaveValue("rf_3");
  await expect(selected).toHaveText("Row 4");
  await expect(flags).toHaveText("3 of 7 records");
  await button(page.locator(".inspector"), "Show all 7 records").click();
  await expect(button(page, "Inspect row 4")).toHaveAttribute("aria-pressed", "true");
  await model.selectOption("dt_ext");
  await button(page, "Use the 9-column demo").click();
  await expect(dataset).toHaveValue("demo_9");
  await expect(model).toHaveValue("dt_ext");
  await expect(flags).toHaveText("4 of 7 records");
  await dataset.selectOption("demo_3");
  await button(page, "Load the held-out sample").click();
  await expect(dataset).toHaveValue("sample");
  await expect(flags).toHaveText("23 of 400 records");
  await button(page, "Test scores").click();
  await expect(page.locator("#test-scores")).toBeFocused();
  await expect(page.locator("#test-scores")).toContainText("It caught 667 of the 1,532 attacks.");
  await page.reload();
  await expect(dataset).toHaveValue("demo_3");
  await expect(model).toHaveValue("dt_3");
  await expect(selected).toHaveText("Row 2");
  await expect(flags).toHaveText("4 of 7 records");
});

test("historical attack counts match the saved evaluation separately from the current data", async ({ page }) => {
  await page.goto("/#/attacks");
  await page.getByRole("link", { name: "Known attack types in test data" }).click();
  await expect(page.locator("#history-title")).toBeFocused();
  await expect(page).toHaveURL(/#\/attacks$/);
  const history = page.locator(".attack-results");
  const detail = history.locator(".attack-inspector");
  const current = page.locator(".traffic .is-suspicious .count-value");
  await button(history, "portsweep").click();
  await expect(detail.locator(".is-current .model-catch-count")).toHaveText("450 of 451");
  await button(history, "nmap").press("Enter");
  await expect(detail.locator(".is-current .model-catch-count")).toHaveText("0 of 245");
  for (const model of MODELS) {
    await page.locator("#attack-model").selectOption(model.id);
    const scores = evaluation.heldout_results[model.id];
    await expect(history.locator("#attack-results-title")).toHaveText(`${model.name} on the test set`);
    await expect(history.locator(".count-value")).toHaveText([
      `${scores.true_positives} of 1,532`, `${scores.false_negatives} of 1,532`, `${scores.false_positives} of 23,663`,
    ]);
    const types = scores.caught_by_attack_type;
    const rows = history.locator("tr:has(.type-button)");
    await expect(rows).toHaveCount(18);
    // The table is grouped by category while Python lists types by frequency.
    const shown = await rows.evaluateAll((list) => Object.fromEntries(list.map((row) =>
      [row.querySelector("button").textContent, row.querySelector(".col-count").textContent])));
    expect(shown).toEqual(Object.fromEntries(types.map((t) => [t.attack_type, `${t.caught} of ${t.of}`])));
    await expect(button(history, "nmap")).toHaveAttribute("aria-pressed", "true");
    await expect(detail.locator(".attack-name")).toHaveText("nmap");
    const nmap = types.find((t) => t.attack_type === "nmap");
    await expect(detail.locator(".is-current .model-catch-count")).toHaveText(`${nmap.caught} of 245`);
    await expect(current).toHaveText("4 of 7");
  }
  await button(history, "rootkit").click();
  await expect(detail.locator(".hidden-note")).toContainText("Too few records");
  await page.getByRole("link", { name: "Predictions in your data" }).click();
  await expect(page.locator("#traffic-title")).toBeFocused();
});

test("the clean and retrospective scores match the frozen report and export separately", async ({ page }) => {
  const saved = JSON.parse(readFileSync(join(PROJECT, "artifacts/ml_v1/evaluation.json"), "utf8"));
  await page.goto("/#/performance");
  const panel = page.getByRole("region", { name: "Final model scores" });
  const pct = (n) => (100 * n).toFixed(2) + "%";
  const fields = ["recall", "accuracy", "fp", "fpr", "precision", "f1", "tp", "fn", "tn"];
  const expected = [["dataset", "model", "rows", "attacks", "normal", ...fields].join(",")];
  for (const key of ["independent", "comparison"]) {
    const cohort = saved[key];
    if (key === "independent") {
      await expect(button(page, "KDDTest+ · clean test")).toHaveAttribute("aria-pressed", "true");
      await expect(panel.locator("[data-model=ml_full] td")).toHaveText("Not evaluated on KDDTest+");
    } else {
      const show = button(page, "KDDTrain+ · retrospective");
      await show.focus();
      await show.press("Enter");
      await expect(show).toHaveAttribute("aria-pressed", "true");
      await expect(show).toBeFocused();
    }
    await expect(panel.locator("tbody tr")).toHaveCount(6);
    for (const [id, { metrics: m }] of Object.entries(cohort.models)) {
      await expect(panel.locator(`[data-model="${id}"] td`)).toHaveText([
        pct(m.recall), pct(m.accuracy), `${count(m.fp)} (${pct(m.fpr)})`,
        pct(m.precision), pct(m.f1), count(m.tp), count(m.fn),
      ]);
      expected.push([cohort.dataset, id, cohort.rows, cohort.attacks, cohort.normal,
        ...fields.map((field) => m[field])].join(","));
    }
  }
  const csv = await download(page, "Export both datasets", "nsl_kdd_evaluation.csv");
  expect(csv.toString("utf8").trimEnd().split("\r\n")).toEqual(expected);
  await page.setViewportSize({ width: 390, height: 844 });
  await button(page, "KDDTest+ · clean test").click();
  await expect(panel.locator("[data-model=ml_full] td")).toHaveText("Not evaluated on KDDTest+");
  await panel.scrollIntoViewIfNeeded();
  await expect(page.getByText(/Swipe or scroll sideways to see false alarms/)).toBeVisible();
  expect(await panel.evaluate((node) => node.scrollLeft)).toBe(0);
  await expect(panel.locator("[data-model=ml_full] td span")).toBeInViewport({ ratio: 1 });
  await panel.focus();
  await panel.press("ArrowRight");
  await expect.poll(() => panel.evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("each metric, matrix and exported score matches the saved evaluation", async ({ page }) => {
  await page.goto("/#/performance");
  await expect(button(page, "KDDTest+ · clean test")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#inspect-model")).toHaveAccessibleName("Inspect KDDTrain+ retrospective results");
  await expect(page.locator(".matrix")).toHaveAccessibleName("Confusion matrix · KDDTrain+ retrospective");
  await expect(page.locator(".duo .readout")).toContainText("93.9% of the KDDTrain+ retrospective sample");
  await expect(page.locator(".split-note")).toContainText("the four original models on five parts of the training set");
  const ids = [...MODELS.map((model) => model.id), "baseline"];
  const scores = evaluation.heldout_results;
  const validation = (id) => id === "baseline"
    ? evaluation.validation_results.find((row) => row.family === id).f1
    : evaluation.chosen_on_validation[id].f1;
  const metrics = ["Recall", "Precision", "F1", "Accuracy"];
  const table = page.getByRole("region", { name: "Comparison table" });
  for (const name of metrics) {
    const toggle = button(page, name);
    await toggle.click();
    await expect(toggle).toHaveAttribute("aria-pressed", "true");
    const values = ids.map((id) => scores[id][name.toLowerCase()]);
    await expect(table.locator("td.comp-highlight")).toHaveText(
      values.map((n) => name === "F1" ? n.toFixed(3) : `${(100 * n).toFixed(1)}%`));
  }
  await expect(table.locator("tbody td.validation-f1")).toHaveText(ids.map((id) => validation(id).toFixed(3)));
  for (const id of ids) {
    await page.locator("#inspect-model").selectOption(id);
    const label = await page.locator("#inspect-model option:checked").innerText();
    await expect(button(table, label)).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator(".matrix td strong")).toHaveText(scores[id].confusion_matrix.flat().map(count));
  }
  const fields = ["recall", "precision", "f1", "accuracy", "true_negatives", "false_positives",
    "false_negatives", "true_positives"];
  const [heading, ...data] = (await download(page, "Export scores", "nsl_kdd_model_comparison.csv"))
    .toString("utf8").trimEnd().split("\r\n");
  expect(heading.split(",")).toEqual(["model", "mean_validation_f1", ...fields.map((f) => "heldout_" + f)]);
  expect(data).toEqual(ids.map((id) => [id, validation(id), ...fields.map((f) => scores[id][f])].join(",")));
});

test.describe("touchscreen", () => {
  test.use({ isMobile: true, hasTouch: true, viewport: { width: 390, height: 844 } });

  test("tap a mark, inspect a row, return to it and open its alerts", async ({ page }) => {
    await page.goto("/#/overview");
    const mark = page.getByRole("option", { name: /^Data row 7,/ });
    await mark.tap();
    await expect(mark).toHaveAttribute("aria-selected", "true");
    await expect(page.locator(".inspector-row")).toHaveText("Row 7");
    await button(page, "Zoom in on the selected record").tap();
    await expect(page.locator(".cube-zoom")).toHaveText("Zoom 1.4×");
    await button(page, "Reset view").tap();
    await expect(page.locator(".cube-zoom")).toHaveText("");
    await tab(page, "analyze").tap();
    await page.locator("details.examples summary").tap();
    await page.getByRole("button", { name: /Classroom demo, 3 columns/ }).tap();
    await button(page, "Show suspicious only").tap();
    const row = button(page, "Inspect row 7");
    await row.tap();
    await expect(page.locator("#record-inspector")).toBeFocused();
    await expect(page.locator(".inspector-id")).toHaveText("c07");
    await button(page, "Back to row 7").tap();
    await expect(row).toBeFocused();
    await page.getByRole("link", { name: "View alerts (4)" }).tap();
    await expect(page.locator(".alert-card .alert-row")).toHaveText(["Row 2", "Row 4", "Row 6", "Row 7"]);
    await tab(page, "overview").tap();
    await expect(mark).toHaveAttribute("aria-selected", "true");
  });
});
