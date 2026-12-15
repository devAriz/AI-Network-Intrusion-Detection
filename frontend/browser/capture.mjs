// Takes screenshots of all six pages at the six screen sizes the project is checked at.
// Run it from the frontend folder while serve_dashboard.py is running:
//   node browser/capture.mjs pass-1
// The pictures go to ..\.verification\screens\<name>\ (ignored by Git).
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const name = process.argv[2] ?? "latest";
const only = process.argv[3]; // optional: one page id, e.g. "overview"
const folder = `../.verification/screens/${name}`;
mkdirSync(folder, { recursive: true });

const SIZES = [[1920, 1080], [1536, 864], [1366, 768], [1280, 720], [768, 1024], [390, 844]];
// "overview-sample" is the Overview with the 400-record held-out sample, the densest example.
// "alerts-table" is the Alerts page in its table layout, with one traffic filter on.
const PAGES = ["overview", "overview-sample", "analyze", "alerts", "alerts-table", "attacks", "performance", "about"];

const browser = await chromium.launch({ channel: process.env.NIDS_BROWSER || "msedge" });
const problems = [];
for (const [width, height] of SIZES) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: "reduce" });
  const page = await context.newPage();
  page.on("pageerror", (e) => problems.push(`${width}x${height} pageerror: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") problems.push(`${width}x${height} console: ${m.text()}`); });
  await page.goto("http://127.0.0.1:8765/#/overview");
  // Load the classroom demo once, so Analyze, Alerts and Attack Statistics show real results.
  await page.goto("http://127.0.0.1:8765/#/analyze");
  await page.locator("details.examples summary").click();
  await page.locator(".examples-panel button", { hasText: "Classroom demo, 3 columns" }).click();
  await page.locator(".results:not(.is-stale)").waitFor({ timeout: 60000 });
  for (const id of PAGES) {
    if (only && !only.split(",").includes(id)) continue;
    await page.goto(`http://127.0.0.1:8765/#/${id.replace(/-(sample|table)$/, "")}`);
    await page.locator("main .page-title").waitFor();
    if (id === "overview-sample") await page.locator("#dataset-select").selectOption("sample");
    if (id === "overview") await page.locator("#dataset-select").selectOption("demo_3");
    if (id === "alerts") await page.getByRole("button", { name: "Each alert", exact: true }).click();
    if (id === "alerts-table") {
      await page.getByRole("button", { name: "Table", exact: true }).click();
      await page.getByRole("button", { name: /^Nothing received/ }).click();
    }
    await page.waitForTimeout(400);
    await page.screenshot({ path: `${folder}/${id}-${width}x${height}.png`, fullPage: false });
    await page.screenshot({ path: `${folder}/${id}-${width}x${height}-full.png`, fullPage: true });
    // A page wider than the screen is a layout bug at this size.
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 1) problems.push(`${id} ${width}x${height}: page is ${overflow}px wider than the screen`);
  }
  await context.close();
}
await browser.close();
console.log(problems.length ? problems.join("\n") : "No console errors or horizontal overflow.");
console.log(`Saved to ${folder}`);
