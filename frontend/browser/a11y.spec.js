// Automated accessibility audit (axe-core, WCAG 2.0-2.2 A and AA rules) of every view in the
// states a visitor sees, at a laptop size and a phone size. Automated rules find only part
// of the problems; keyboard and contrast were also checked by hand (see FINAL_TEST_REPORT).
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const STATES = [
  { name: "Overview, 3-D", path: "/#/overview" },
  { name: "Overview, flat", path: "/#/overview", act: (page) => page.locator(".field-mode button", { hasText: "Flat" }).click() },
  { name: "Overview, 400-record sample", path: "/#/overview", act: (page) => page.locator("#dataset-select").selectOption("sample") },
  { name: "Overview, model can't read file", path: "/#/overview", act: (page) => page.locator("#model-select").selectOption("rf_ext") },
  { name: "Analyze CSV, empty", path: "/#/analyze" },
  { name: "Analyze CSV, results", path: "/#/analyze", demo: true, act: (page) => page.locator(".download-preview summary").click() },
  { name: "Analyze CSV, rejected file", path: "/#/analyze", act: async (page) => {
    await page.locator('input[type="file"]').setInputFiles({ name: "bad.csv", mimeType: "text/csv", buffer: Buffer.from("id,bytes_sent\n1,2\n") });
    await page.locator(".analyze-error").waitFor();
  } },
  { name: "Alerts, start", path: "/#/alerts" },
  { name: "Alerts, cards", path: "/#/alerts", demo: true },
  { name: "Alerts, table with filter", path: "/#/alerts", demo: true, act: async (page) => {
    await page.getByRole("button", { name: "Table", exact: true }).click();
    await page.getByRole("button", { name: /^Nothing received/ }).click();
  } },
  { name: "Alerts, groups", path: "/#/alerts", demo: true, act: (page) => page.getByRole("button", { name: "Group by inputs", exact: true }).click() },
  { name: "Attack Statistics", path: "/#/attacks", demo: true, act: (page) => page.getByRole("button", { name: "Compare all four models on this file" }).click() },
  { name: "Model Performance", path: "/#/performance" },
  { name: "About the Model", path: "/#/about" },
];

for (const [width, height] of [[1366, 768], [390, 844]]) {
  test.describe(`${width}x${height}`, () => {
    test.use({ viewport: { width, height } });
    for (const state of STATES) {
      test(state.name, async ({ page }) => {
        if (state.demo) {
          await page.goto("/#/analyze");
          await page.locator("details.examples summary").click();
          await page.locator(".examples-panel button", { hasText: "Classroom demo, 3 columns" }).click();
          await page.locator(".results:not(.is-stale)").waitFor({ timeout: 60000 });
        }
        await page.goto(state.path);
        await page.locator("main .page-title").waitFor();
        if (state.act) await state.act(page);
        await page.waitForTimeout(300);
        const results = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
          .analyze();
        const found = results.violations.map((v) =>
          `${v.id} (${v.impact}): ${v.help}\n  ${v.nodes.slice(0, 4).map((n) => n.target.join(" ")).join("\n  ")}`);
        expect(found, found.join("\n")).toEqual([]);
      });
    }
  });
}
