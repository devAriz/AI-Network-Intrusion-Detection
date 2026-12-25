// Uses the real local server and predict_csv.py. Keep the original four-model
// regression journeys independent from these wider input schemas.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ADDITIONAL_MODELS, cli, PROJECT, sentence } from "./cli.js";

const trainingExample = "data/example_ml_training.csv";
const sample = readFileSync(join(PROJECT, trainingExample), "utf8").trimEnd().split(/\r?\n/);
const select = (page) => page.locator("#analyze-model");
const upload = (page) => page.locator('input[type="file"]');
const button = (page, name) => page.getByRole("button", { name, exact: true });
const tab = (page, id) => page.locator(`nav a[href="#/${id}"]`).click();
const current = (page) => page.locator(".results:not(.is-stale) .results-source").first();
const summaries = {
  ml_compact: "On the KDDTest+ clean test (22,544 records), recall was 80.54% and accuracy was 84.66%. "
    + "There were 962 false alarms among 9,711 normal records (9.91%).",
  ml_full: "Not evaluated on KDDTest+. In the retrospective KDDTrain+ comparison (25,195 records), "
    + "recall was 88.64% and accuracy was 94.19%. There were 1,289 false alarms among 23,663 normal records (5.45%).",
};

async function download(page, name) {
  const [file] = await Promise.all([page.waitForEvent("download"), button(page, name).click()]);
  return readFileSync(await file.path());
}

async function runExample(page) {
  await page.locator("details.examples summary").click();
  await page.locator(".examples-panel button", { hasText: "Training example, 40 columns" }).click();
  await expect(current(page)).toContainText("example_ml_training.csv");
}

async function checkOverflow(page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth))
    .toBeLessThanOrEqual(0);
}

test.beforeEach(async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (event) => { if (event.type() === "error") errors.push(event.text()); });
  page.errors = errors;
  await page.goto("/#/analyze");
});

test.afterEach(async ({ page }) => {
  expect(page.errors).toEqual([]);
});

test("the recommended example changes both choices with one prediction request", async ({ page }) => {
  await expect(select(page)).toHaveValue("dt_3");
  await upload(page).setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await expect(current(page)).toContainText("example_unlabeled.csv");
  await tab(page, "alerts");
  const original = page.locator(".trust-note");
  await expect(original).toContainText("retrospective comparison used 25,195 held-out KDDTrain+ records");
  await expect(original).toContainText("670 of the 807 records it flagged were labelled attacks and 137 were false alarms");
  await expect(original).toContainText("missed 862 of 1,532 attacks");
  await tab(page, "analyze");
  const option = select(page).locator("option", { hasText: "Recommended" });
  const recommendedId = await option.getAttribute("value");
  const recommended = ADDITIONAL_MODELS.find((model) => model.id === recommendedId);
  expect(recommended).toBeDefined();
  const requests = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname === "/api/predict") requests.push(url.searchParams.get("model"));
  });

  const shortcut = button(page, "Try the recommended model on an example");
  await shortcut.focus();
  await expect(shortcut).toBeFocused();
  await shortcut.press("Enter");
  await expect(select(page)).toHaveValue(recommended.id);
  await expect(current(page)).toContainText(`${recommended.name} from example_ml_training.csv`);
  expect(requests).toEqual([recommended.id]);
  await expect(shortcut).toBeFocused();
  await expect(page.locator(".change-note")).toHaveCount(0);
  await expect(page.locator(".analyze-error")).toHaveCount(0);
  await tab(page, "overview");
  await expect(page.getByRole("combobox", { name: "Model", exact: true })).toHaveValue("dt_3");
  await tab(page, "analyze");
  await expect(select(page)).toHaveValue(recommended.id);
  await expect(current(page)).toContainText("example_ml_training.csv");
});

for (const [id, width] of [["ml_compact", 16], ["ml_full", 40]]) {
  test(`${id} template, training example, and alerts match the real CLI`, async ({ page }) => {
    test.setTimeout(600000);
    const model = ADDITIONAL_MODELS.find((m) => m.id === id);
    expect(model).toBeDefined();
    await expect(select(page).locator("optgroup")).toHaveCount(2);
    await expect(select(page).locator("optgroup").first().locator("option")).toHaveCount(4);
    await expect(select(page).locator("optgroup").last().locator("option")).toHaveCount(2);
    await expect(select(page).locator("option", { hasText: "Recommended" })).toHaveCount(1);
    await select(page).selectOption(id);
    await expect(page.locator("#model-evaluation")).toHaveText(summaries[id]);
    await expect(select(page)).toHaveAccessibleDescription(
      `Include all ${width} required columns in any order. Extra columns are kept. ${summaries[id]}`,
    );
    const template = await download(page, "Download a template");
    const names = template.toString("utf8").split("\r\n")[0].split(",");
    expect(names[0]).toBe("connection_id");
    expect(names.length).toBe(width + 1);
    const help = page.locator(".needs-details summary");
    await help.click();
    await expect(page.locator(".wide-needs dt")).toHaveText(names.slice(1));
    await page.locator(".wide-needs").press("End");
    await expect(page.locator(".wide-needs dt").last()).toBeInViewport();
    await help.click();

    const single = await cli(template, id);
    expect(single.ok).toBe(true);
    await upload(page).setInputFiles({ name: "template.csv", mimeType: "text/csv", buffer: template });
    await expect(current(page)).toContainText(`${model.name} from template.csv`);
    expect(await download(page, "Download CSV with predictions")).toEqual(single.csv);

    const expected = await cli(trainingExample, id);
    expect(expected.ok).toBe(true);
    const lines = expected.csv.toString("utf8").trimEnd().split("\r\n");
    const flagged = lines.slice(1).filter((line) => line.endsWith(",Suspicious"));
    expect(lines).toHaveLength(401);
    expect(flagged.length).toBeGreaterThan(0);
    await runExample(page);
    await expect(current(page)).toContainText(model.name);
    await expect(page.locator(".result-counts .is-suspicious .count-value")).toHaveText(`${flagged.length} of 400`);
    expect(await download(page, "Download CSV with predictions")).toEqual(expected.csv);
    await expect(page.locator("#record-inspector .values:not(.is-muted) dt")).toHaveCount(width);
    await expect(page.locator("#record-inspector .values.is-muted dt")).toHaveCount(40 - width);
    await checkOverflow(page);
    await tab(page, "alerts");
    await expect(current(page)).toContainText(model.name);
    const expectedAlerts = Buffer.from([lines[0], ...flagged, ""].join("\r\n"));
    expect(await download(page, "Download alerts CSV")).toEqual(expectedAlerts);
    const card = page.locator(".alert-card").first();
    await card.locator(".card-fields summary").first().click();
    await expect(card.locator(".values:not(.is-muted) dt")).toHaveCount(width);
    await button(page, "Table").click();
    await expect(page.locator("#alert-details .values:not(.is-muted) dt")).toHaveCount(width);
    await expect(page.locator(".trust-note")).toContainText(summaries[id]);
    await expect(page.locator(".trust-note")).not.toContainText("NaN");
    await checkOverflow(page);

    await tab(page, "attacks");
    const traffic = page.locator("section.traffic");
    await expect(traffic.locator(".results-source")).toContainText(model.name);
    await button(traffic, "Compare all six models on this file").click();
    await expect(traffic.locator(".compare-summary")).toContainText("6 models");
    await expect(traffic.locator(".compare-table tbody tr")).toHaveCount(6);
    await expect(traffic.locator(".compare-table .is-selected")).toContainText(model.name);
    await expect(traffic.locator(".compare-table .is-selected td").first()).toContainText(String(flagged.length));
    await button(traffic, "Overview example").click();
    await expect(traffic.locator(".compare-table tbody tr")).toHaveCount(4);
    await button(traffic, "Current analysis").click();
    await expect(traffic.locator(".compare-table tbody tr")).toHaveCount(6);
    await tab(page, "analyze");
    await button(page, "Clear file").click();
    await tab(page, "alerts");
    await page.getByRole("button", { name: /Show alerts for the training example/ }).click();
    await expect(current(page)).toContainText(`${model.name} from example_ml_training.csv`);
  });
}

test("missing columns and invalid rates show Python’s error and recover without stale labels", async ({ page }) => {
  test.setTimeout(600000);
  await select(page).selectOption("ml_compact");
  const template = await download(page, "Download a template");
  await upload(page).setInputFiles({ name: "compact.csv", mimeType: "text/csv", buffer: template });
  await expect(current(page)).toContainText("compact.csv");

  const incompatible = await cli(template, "ml_full");
  expect(incompatible.ok).toBe(false);
  await select(page).selectOption("ml_full");
  const error = page.locator(".analyze-error");
  await expect(error).toContainText(sentence(incompatible.message));
  await expect(error).toContainText("missing 24 of the 40");
  await error.locator("summary").click();
  await expect(error.locator("code")).toHaveCount(24);
  await expect(page.locator(".results")).toHaveCount(0);
  await expect(page.locator(".flag-count")).toHaveCount(0);
  await error.getByRole("button", { name: /^Use .*16 features/ }).click();
  await expect(select(page)).toHaveValue("ml_compact");
  await expect(current(page)).toContainText("compact.csv");

  const row = sample[1].split(",");
  row[sample[0].split(",").indexOf("serror_rate")] = "1.2";
  const buffer = Buffer.from([sample[0], row.join(","), ""].join("\r\n"));
  const bad = await cli(buffer, "ml_compact");
  expect(bad.ok).toBe(false);
  await upload(page).setInputFiles({ name: "bad-rate.csv", mimeType: "text/csv", buffer });
  await expect(error).toContainText(sentence(bad.message));
  await expect(error).toContainText("serror_rate");
  await expect(error.getByRole("button", { name: /^Use / })).toHaveCount(0);
  await expect(page.locator(".results")).toHaveCount(0);
  await upload(page).setInputFiles(join(PROJECT, "data", "example_unlabeled.csv"));
  await expect(error).toContainText("missing 13 of the 16");
  await button(error, "Try the training example").click();
  await expect(current(page)).toContainText("example_ml_training.csv");
  await expect(error).toHaveCount(0);
});

test("the phone layout scrolls inside the wide tables and preserves row focus", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await select(page).press("End");
  await expect(page.locator("#model-evaluation")).toHaveText(summaries.ml_full);
  await select(page).press("ArrowUp");
  await expect(page.locator("#model-evaluation")).toHaveText(summaries.ml_compact);
  await checkOverflow(page);
  await select(page).press("ArrowDown");
  await expect(select(page)).toBeFocused();
  await expect(select(page)).toHaveValue("ml_full");
  await expect(page.locator("#model-evaluation")).toHaveText(summaries.ml_full);
  await runExample(page);
  await checkOverflow(page);
  const table = page.getByRole("region", { name: "Prediction results" });
  await table.focus();
  await table.press("ArrowRight");
  await expect.poll(() => table.evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);
  const row = table.locator(".row-button").first();
  const number = await row.innerText();
  await row.press("Enter");
  const inspector = page.locator("#record-inspector");
  await expect(inspector).toBeFocused();
  await expect(inspector.locator(".inspector-row")).toHaveText(`Row ${number}`);
  await expect(inspector.locator("dt")).toHaveCount(40);
  await inspector.press("End");
  await expect(inspector.locator(".back-to-row")).toBeInViewport();
  await inspector.locator(".back-to-row").click();
  await expect(row).toBeFocused();
  await checkOverflow(page);
  const audit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map((v) => [v.id, v.nodes.map((node) => node.target)])).toEqual([]);
});
