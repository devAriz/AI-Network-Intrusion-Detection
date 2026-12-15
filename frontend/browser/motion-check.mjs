// Checks the dashboard's animations with motion ALLOWED (the Playwright tests run with
// reduced motion), then checks that reduced motion keeps the page still. Run from the
// frontend folder with the server on 127.0.0.1:8765:
//   node browser/motion-check.mjs
// It prints each check and exits with 1 if one fails.
import { chromium } from "@playwright/test";

const results = [];
const check = (ok, text) => results.push(`${ok ? "PASS" : "FAIL"}  ${text}`);
const COUNT = ".breakdown .count.is-suspicious .count-value";

// Records every number the Overview's Suspicious count shows, starting before the page's
// own scripts run. Reading the count once from the test can't tell whether it moved: the
// whole count-up lasts about half a second, and when that one reading happens depends on
// how busy the computer is. The record shows the full sequence instead.
function recordCount() {
  const shown = (window.__countShown = []);
  new MutationObserver(() => {
    const el = document.querySelector(".breakdown .count.is-suspicious .count-value");
    if (!el) return;
    const number = el.textContent.split(" ")[0];
    if (shown[shown.length - 1] !== number) shown.push(number);
  }).observe(document, { childList: true, subtree: true, characterData: true });
}
const countShown = (page) => page.evaluate(() => window.__countShown.slice());
// True when every number is a whole number from `low` to `high` and none goes the wrong way.
function steady(numbers, low, high, upwards) {
  return numbers.every((n, i) => /^\d+$/.test(n) && Number(n) >= low && Number(n) <= high
    && (i === 0 || (upwards ? Number(n) >= Number(numbers[i - 1]) : Number(n) <= Number(numbers[i - 1]))));
}
// Waits until the count shows `value`, then a little longer than one count-up, so a number
// that kept changing afterwards would be recorded too.
async function settleAt(page, value) {
  await page.waitForFunction((v) => window.__countShown.at(-1) === v, value, { timeout: 15000 });
  await page.waitForTimeout(700);
}
const running = (page, selector) => page.evaluate((s) => [...document.querySelectorAll(s)]
  .some((el) => el.getAnimations().some((a) => a.playState === "running")), selector);

const browser = await chromium.launch({ channel: process.env.NIDS_BROWSER || "msedge" });
const errors = [];
const watch = (page) => {
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
};

// ---- Motion allowed -------------------------------------------------------------------
const page = await browser.newPage({ viewport: { width: 1366, height: 768 }, reducedMotion: "no-preference" });
watch(page);
await page.addInitScript(recordCount);

await page.goto("http://127.0.0.1:8765/#/overview");
const count = page.locator(COUNT);
await count.waitFor();
await settleAt(page, "4");
const opening = await countShown(page);
check(opening[0] === "0" && opening.at(-1) === "4" && (await count.innerText()).startsWith("4 "),
  `Overview count runs up from 0 and ends at 4 (shown: ${opening.join(" → ")})`);
check(opening.some((n) => /^\d+$/.test(n) && Number(n) > 0 && Number(n) < 4),
  "the count was seen moving: it passed through numbers between 0 and 4");
check(steady(opening, 0, 4, true), "every number shown lay between 0 and 4 and never went down");

// The cube's opening turn moves the marks, then stops.
await page.reload();
const mark = page.locator(".cube-stage [role=option]").first();
await mark.waitFor();
const t0 = await mark.getAttribute("transform");
await page.waitForTimeout(200);
const t1 = await mark.getAttribute("transform");
await page.waitForTimeout(1400);
const t2 = await mark.getAttribute("transform");
await page.waitForTimeout(300);
check(t0 !== t1, "the 3-D field turns into place when it opens");
check(t2 === await mark.getAttribute("transform"), "the opening turn stops");

await settleAt(page, "4");
const beforeSwitch = (await countShown(page)).length;
await page.locator("#model-select").selectOption("rf_3");
await page.waitForTimeout(60);
check(await running(page, ".pulse"), "a model change pulses the mark whose label changed");
await settleAt(page, "3");
const switched = (await countShown(page)).slice(beforeSwitch - 1);
check((await count.innerText()).startsWith("3 ") && steady(switched, 3, 4, false),
  `after the model change the count ends at 3 without passing it (shown: ${switched.join(" → ")})`);

await page.locator(".cube-stage").focus();
await page.keyboard.press("ArrowRight");
await page.waitForTimeout(30);
check(await running(page, ".selection .halo"), "a new selection plays the halo animation");

await page.locator('nav a[href="#/performance"]').click();
await page.waitForTimeout(30);
check(await running(page, ".view-enter"), "changing page plays the fade-in");
check(await running(page, ".importance-track span"), "feature importance bars grow in");

// Slow the server's answer down to see the loading bar.
await page.route("**/api/predict**", async (route) => {
  await new Promise((resolve) => setTimeout(resolve, 1500));
  await route.continue();
});
await page.goto("http://127.0.0.1:8765/#/analyze");
await page.locator('input[type="file"]').setInputFiles({
  name: "two.csv", mimeType: "text/csv",
  buffer: Buffer.from("duration_seconds,bytes_sent,bytes_received\n0,0,0\n0.5,320,1200\n"),
});
await page.waitForTimeout(300);
check(await page.locator(".busy-bar").isVisible(), "a loading bar shows while Python is analyzing");
check(await running(page, ".busy-bar"), "the loading bar moves");
await page.locator(".results:not(.is-stale)").waitFor({ timeout: 30000 });
check(await page.locator(".busy-bar").count() === 0, "the loading bar goes away with the results");
await page.waitForTimeout(700);
check((await page.locator(".results .result-counts .is-suspicious .count-value").innerText()).startsWith("1 "),
  "the Analyze count ends at the exact value (1 of 2)");
await page.close();

// ---- Reduced motion -------------------------------------------------------------------
const calm = await browser.newPage({ viewport: { width: 1366, height: 768 }, reducedMotion: "reduce" });
watch(calm);
await calm.addInitScript(recordCount);
await calm.goto("http://127.0.0.1:8765/#/overview");
const calmMark = calm.locator(".cube-stage [role=option]").first();
await calmMark.waitFor();
const still = await calmMark.getAttribute("transform");
await settleAt(calm, "4");
check((await countShown(calm)).join(" ") === "4", `with reduced motion the count shows 4 at once (shown: ${(await countShown(calm)).join(" → ")})`);
check(still === await calmMark.getAttribute("transform"), "with reduced motion the 3-D field does not turn");
await calm.locator("#model-select").selectOption("rf_3");
await settleAt(calm, "3");
check((await countShown(calm)).join(" ") === "4 3", "with reduced motion a model change shows 3 at once");
await calm.locator('nav a[href="#/performance"]').click();
await calm.waitForTimeout(30);
check(!(await running(calm, ".view-enter, .importance-track span")), "with reduced motion pages and bars appear without animation");
await calm.close();

check(errors.length === 0, `no console errors${errors.length ? ": " + errors.join("; ") : ""}`);
await browser.close();
console.log(results.join("\n"));
process.exit(results.some((r) => r.startsWith("FAIL")) ? 1 : 0);
