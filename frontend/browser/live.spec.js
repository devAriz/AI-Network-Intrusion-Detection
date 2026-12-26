// The Live Monitor tab with made-up detector answers, so no detector has to run.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const S = 1_000_000;
const NOW = 1_798_107_516 * S;
const START = NOW - 36 * S;       // the last full window
const alert = {
  source: "192.168.43.20", target: "this laptop (192.168.43.10)", start_us: START, end_us: START + 30 * S,
  raised_us: NOW, windows: 1, chance: 0.865,
  numbers: { connections: 501, ports: 498, same_port: 2, no_reply_share: 0.996, avg_sent: 0.1, avg_received: 0.1, avg_seconds: 0.004 },
};
const quiet = {
  ok: true, available: true, running: true, error: "", updated_us: NOW, lag_seconds: 0.2, dropped: 0,
  open_connections: 12, recording: false, alerts: [],
  window: { start_us: START + 30 * S, connections: 41, reasons: [] },
  last_window: { start_us: START, connections: 77, pairs: 9, alerts: 0, reliable: true, reasons: [] },
};
const older = { ...alert, source: "internet device 1", start_us: START - 300 * S, end_us: START - 270 * S, raised_us: START - 264 * S, windows: 2 };
const STATES = {
  stopped: [{ ok: true, available: true, running: false, error: "", updated_us: null, alerts: [] }, "Detector stopped"],
  quiet: [quiet, "No alert"],
  alert: [{ ...quiet, recording: true, alerts: [alert, older] }, "Possible attack"],
  unreliable: [{ ...quiet, dropped: 830, window: { ...quiet.window, reasons: ["packets were dropped"] } }, "Can't tell right now"],
};

async function show(page, answer) {
  await page.route("**/api/live/status", (route) => route.fulfill({ json: answer }));
  await page.goto("/#/live");
}

for (const [width, height] of [[1366, 768], [390, 844]]) {
  test.describe(`${width}x${height}`, () => {
    test.use({ viewport: { width, height } });
    for (const [name, [answer, title]] of Object.entries(STATES)) {
      test(`Live Monitor, ${name}`, async ({ page }, info) => {
        const errors = [];
        page.on("pageerror", (e) => errors.push(e.message));
        page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
        await show(page, answer);
        await expect(page.getByTestId("live-headline").locator("strong")).toHaveText(title);
        await expect(page.locator("main")).toContainText("does not find hidden malware or botnets");
        await expect(page.locator('nav a[href="#/live"]')).toHaveAttribute("aria-current", "page");
        expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)).toBe(false);
        const { violations } = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
        expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
        await page.screenshot({ path: info.outputPath(`live-${name}-${width}.png`), fullPage: true });
        expect(errors).toEqual([]);
      });
    }
  });
}

test("an alert shows its seven numbers, and older alerts can be opened", async ({ page }) => {
  await show(page, STATES.alert[0]);
  await expect(page.getByTestId("live-headline")).toContainText("tried 498 different ports in 30 seconds");
  const alerts = page.locator(".live-alert");
  await expect(alerts).toHaveCount(2);
  await expect(alerts.first().locator("dd")).toHaveCount(7);
  await expect(alerts.first().locator("dl")).toBeVisible();
  await expect(alerts.last().locator("dl")).toBeHidden();
  await alerts.last().locator("summary").click();
  await expect(alerts.last()).toContainText("strongest of 2 windows");
});

test("an alert from an unreliable window is marked before and after it is opened", async ({ page }) => {
  const doubtful = { ...older, reasons: ["packets were dropped"] };
  await show(page, { ...quiet, alerts: [{ ...alert, reasons: [] }, doubtful] });
  const alerts = page.locator(".live-alert");
  await expect(alerts.first()).not.toContainText("nreliable");
  await expect(alerts.last().locator("summary")).toContainText("Unreliable window");
  await alerts.last().locator("summary").click();
  await expect(alerts.last().locator(".live-alert-note")).toContainText("Capture was unreliable in at least one of these windows: packets were dropped.");
});

test("the page follows the detector, and only asks while the tab is open", async ({ page }) => {
  let answer = quiet;
  let asked = 0;
  await page.route("**/api/live/status", (route) => { asked += 1; return route.fulfill({ json: answer }); });
  await page.goto("/#/live");
  const title = page.getByTestId("live-headline").locator("strong");
  await expect(title).toHaveText("No alert");
  answer = STATES.alert[0];
  await expect(title).toHaveText("Possible attack");
  answer = { ...answer, running: false, error: "It stopped without closing properly." };
  await expect(title).toHaveText("Detector stopped");
  await expect(page.locator("main")).toContainText("Alerts before it stopped");
  await expect(page.locator("main code")).toContainText("live_detector.py --interface Wi-Fi");
  await page.locator('nav a[href="#/overview"]').click();
  await expect(page.locator(".overview")).toBeVisible();
  const before = asked;
  await page.waitForTimeout(2500);
  expect(asked).toBe(before);
});

test("an old No alert leaves the screen when the server stops answering", async ({ page }) => {
  let silent = false;
  await page.route("**/api/live/status", (route) => (silent ? undefined : route.fulfill({ json: quiet })));
  await page.goto("/#/live");
  const title = page.getByTestId("live-headline").locator("strong");
  await expect(title).toHaveText("No alert");
  silent = true;
  await expect(title).toHaveText("No connection to the dashboard", { timeout: 8000 });
  await expect(page.getByTestId("live-headline")).toContainText("did not answer in time");
  silent = false;
  await expect(title).toHaveText("No alert", { timeout: 8000 });
});

test("without the live model the tab is hidden and a direct link explains why", async ({ page }) => {
  await show(page, { ...STATES.stopped[0], available: false });
  await expect(page.locator("main")).toContainText("needs the live model");
  await expect(page.locator('nav a[href="#/live"]')).toHaveCount(0);
});

test("the header says Live on the Live Monitor page only", async ({ page }) => {
  await show(page, quiet);
  const label = page.locator("header .mode");
  await expect(label).toHaveText("Live on this laptop");
  for (const path of ["overview", "analyze", "alerts", "attacks", "performance", "about", "radar", "game"]) {
    await page.goto(`/#/${path}`);
    await expect(label).toHaveText("Offline analysis");
  }
});
