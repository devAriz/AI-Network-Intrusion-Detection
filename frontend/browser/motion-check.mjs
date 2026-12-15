// Checks the dashboard's animations with motion ALLOWED (the Playwright tests run with
// reduced motion). Run from the frontend folder with the server on 127.0.0.1:8765:
//   node browser/motion-check.mjs
// It prints each check and exits with 1 if one fails.
import { chromium } from "@playwright/test";

const results = [];
const check = (ok, text) => results.push(`${ok ? "PASS" : "FAIL"}  ${text}`);

const browser = await chromium.launch({ channel: process.env.NIDS_BROWSER || "msedge" });
const page = await browser.newPage({ viewport: { width: 1366, height: 768 }, reducedMotion: "no-preference" });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

await page.goto("http://127.0.0.1:8765/#/overview");
const count = page.locator(".breakdown .count.is-suspicious .count-value");
await count.waitFor();
const early = (await count.innerText()).split(" ")[0];
await page.waitForTimeout(900);
check((await count.innerText()).startsWith("4 "), `Overview count runs up and ends at 4 (seen early: ${early})`);
check(early !== "4", "the count was still moving right after loading");

const running = (selector) => page.evaluate((s) => [...document.querySelectorAll(s)]
  .some((el) => el.getAnimations().some((a) => a.playState === "running")), selector);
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

await page.locator("#model-select").selectOption("rf_3");
await page.waitForTimeout(60);
check(await running(".pulse"), "a model change pulses the mark whose label changed");
await page.waitForTimeout(900);
check((await count.innerText()).startsWith("3 "), "after the model change the count ends at 3");

await page.locator(".cube-stage").focus();
await page.keyboard.press("ArrowRight");
await page.waitForTimeout(30);
check(await running(".selection .halo"), "a new selection plays the halo animation");

await page.locator('nav a[href="#/performance"]').click();
await page.waitForTimeout(30);
check(await running(".view-enter"), "changing page plays the fade-in");
check(await running(".importance-track span"), "feature importance bars grow in");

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
check(await running(".busy-bar"), "the loading bar moves");
await page.locator(".results:not(.is-stale)").waitFor({ timeout: 30000 });
check(await page.locator(".busy-bar").count() === 0, "the loading bar goes away with the results");
await page.waitForTimeout(700);
check((await page.locator(".results .result-counts .is-suspicious .count-value").innerText()).startsWith("1 "),
  "the Analyze count ends at the exact value (1 of 2)");

check(errors.length === 0, `no console errors${errors.length ? ": " + errors.join("; ") : ""}`);
await browser.close();
console.log(results.join("\n"));
process.exit(results.some((r) => r.startsWith("FAIL")) ? 1 : 0);
