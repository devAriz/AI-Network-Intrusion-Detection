// Model Performance and About the Model: feature importance, the architecture diagram and
// the short model names in menus. Needs serve_dashboard.py on 127.0.0.1:8765.
import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.errors = errors;
});

test.afterEach(async ({ page }) => {
  expect(page.errors).toEqual([]);
});

test("Performance shows each model's feature importance, and the baseline has none", async ({ page }) => {
  await page.goto("/#/performance");
  const panel = page.locator(".importance-panel");
  await expect(panel.locator("tbody th")).toHaveText(["Bytes sent", "Bytes received", "Duration (s)"]);
  await expect(panel.locator("tbody td.num")).toHaveText(["94.7%", "5.0%", "0.4%"]);
  await page.locator("#inspect-model").selectOption("rf_ext");
  await expect(panel.locator("tbody tr")).toHaveCount(9);
  await expect(panel.locator("tbody th").nth(2)).toHaveText("Service = http");
  await expect(panel.locator(".is-rest td.num")).toHaveText("about 12.0%");
  await page.locator("#inspect-model").selectOption("baseline");
  await expect(panel).toContainText("The baseline reads no inputs at all");
  await expect(panel.locator("table")).toHaveCount(0);
  // Clicking a table row selects the same model in the menu.
  await page.getByRole("button", { name: "Random forest · 3 features" }).click();
  await expect(page.locator("#inspect-model")).toHaveValue("rf_3");
  await expect(panel.locator("tbody td.num").first()).toHaveText("56.9%");
});

test("About explains the problem and has a keyboard-friendly architecture diagram", async ({ page }) => {
  await page.goto("/#/about");
  await expect(page.locator(".objectives li")).toHaveCount(6);
  await expect(page.locator(".future-list dt")).toHaveCount(5);
  await expect(page.locator(".source-list")).toContainText("125,973 records");
  await expect(page.locator(".source-list")).toContainText("Tavallaee");

  const detail = page.locator("#architecture-detail");
  await expect(detail.locator("h4")).toContainText("Local server");
  await page.getByRole("button", { name: /Prediction code/ }).click();
  await expect(detail).toContainText("read_rows()");
  await expect(page.getByRole("button", { name: /Prediction code/ })).toHaveAttribute("aria-pressed", "true");

  // Arrow keys move along the row; Home and End jump to its ends.
  await page.keyboard.press("ArrowRight");
  await expect(detail.locator("h4")).toContainText("Trusted model");
  await expect(page.getByRole("button", { name: /Trusted model/ })).toBeFocused();
  await expect(detail).toContainText("Never loaded from an upload");
  await page.keyboard.press("Home");
  await expect(detail.locator("h4")).toContainText("Your CSV file");
  await page.keyboard.press("End");
  await expect(detail.locator("h4")).toContainText("Trusted model");
  // Tab goes to the other row (one stop per row), where arrows work the same way.
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /Public dataset/ })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(detail.locator("h4")).toContainText("Public dataset");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await expect(detail.locator("h4")).toContainText("Training and testing");
  await expect(detail).toContainText("Never tunes on the test records");

  // Explore a model: readable input names.
  await page.locator("#about-model").selectOption("dt_ext");
  await expect(page.locator(".importance li").nth(1)).toContainText("Service = ecr_i");
});

test("menus use short model names; the original model is named in the note", async ({ page }) => {
  await page.goto("/#/overview");
  await expect(page.locator("#model-select option")).toHaveText([
    "Decision tree · 3 features", "Random forest · 3 features",
    "Decision tree · 9 features (not for this file)", "Random forest · 9 features (not for this file)",
  ]);
  await expect(page.locator(".settings")).toContainText("The original Stage 3 model, used by default.");
  await page.locator("#dataset-select").selectOption("demo_9");
  await expect(page.locator("#model-select option").nth(2)).toHaveText("Decision tree · 9 features");
  await page.goto("/#/analyze");
  await expect(page.locator("#analyze-model option").first()).toHaveText("Decision tree · 3 features");
});
