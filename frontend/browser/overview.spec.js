import { test, expect } from "@playwright/test";

// The Overview's 3-D Prediction field and its flat alternative. Run with the local server
// on 127.0.0.1:8765 serving the current build (see frontend/README.md).

const cube = (page) => page.locator(".cube-stage");
const option = (page, row) => page.locator(`.cube-stage [role=option][aria-label^="Data row ${row},"]`);
const inspectorRow = (page) => page.locator(".inspector-row");

// The middle of a mark on the screen, for clicking it.
async function centreOf(locator) {
  const box = await locator.locator(".shape").first().boundingBox();
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

test.beforeEach(async ({ page }) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.errors = errors;
  await page.goto("/#/overview");
  await expect(cube(page)).toBeVisible();
});

test.afterEach(async ({ page }) => {
  expect(page.errors).toEqual([]);
});

test("the 3-D field shows every record, with keyboard selection and view keys", async ({ page }) => {
  await expect(page.locator(".field-mode button[aria-pressed=true]")).toHaveText(/3-D/);
  await expect(cube(page).locator("[role=option]")).toHaveCount(7);
  await expect(cube(page).locator(".mark.is-suspicious")).toHaveCount(4);
  await expect(inspectorRow(page)).toHaveText("Row 2");
  await expect(cube(page)).toHaveAttribute("aria-activedescendant", /-2$/);
  await expect(page.locator(".field-caption")).toContainText("Rows 2 and 6 have identical values");

  await cube(page).focus();
  await page.keyboard.press("ArrowRight");
  await expect(inspectorRow(page)).toHaveText("Row 3");
  await page.keyboard.press("End");
  await expect(inspectorRow(page)).toHaveText("Row 7");
  await page.keyboard.press("Home");
  await expect(inspectorRow(page)).toHaveText("Row 1");

  // Shift + arrows turn the view without changing the selection.
  const before = await option(page, 4).getAttribute("transform");
  await page.keyboard.press("Shift+ArrowRight");
  await expect.poll(() => option(page, 4).getAttribute("transform")).not.toBe(before);
  await expect(inspectorRow(page)).toHaveText("Row 1");

  // + zooms in, 0 resets.
  const zoomOut = page.getByRole("button", { name: "Zoom out" });
  await expect(zoomOut).toBeDisabled();
  await page.keyboard.press("+");
  await expect(page.locator(".cube-zoom")).toHaveText("Zoom 1.4×");
  await expect(zoomOut).toBeEnabled();
  await page.keyboard.press("0");
  await expect(page.locator(".cube-zoom")).toHaveText("");
  // Back at the starting view (no zoom, so the selection doesn't affect positions).
  await expect.poll(() => option(page, 4).getAttribute("transform")).toBe(before);
});

test("clicking a mark selects it; dragging turns the cube and selects nothing", async ({ page }) => {
  const p = await centreOf(option(page, 4));
  await page.mouse.click(p.x, p.y);
  await expect(inspectorRow(page)).toHaveText("Row 4");

  const before = await option(page, 1).getAttribute("transform");
  const start = await centreOf(option(page, 5));
  await page.mouse.move(start.x - 40, start.y + 60);
  await page.mouse.down();
  await page.mouse.move(start.x + 80, start.y + 40, { steps: 8 });
  await page.mouse.up();
  expect(await option(page, 1).getAttribute("transform")).not.toBe(before);
  await expect(inspectorRow(page)).toHaveText("Row 4");

  // The buttons turn, tilt, zoom and reset.
  for (const name of ["Turn left", "Turn right", "Tilt to look from above", "Tilt to look from the side"]) {
    const was = await option(page, 1).getAttribute("transform");
    await page.getByRole("button", { name }).click();
    await expect.poll(() => option(page, 1).getAttribute("transform")).not.toBe(was);
  }
  await page.getByRole("button", { name: "Zoom in on the selected record" }).click();
  await page.getByRole("button", { name: "Zoom in on the selected record" }).click();
  await expect(page.locator(".cube-zoom")).toHaveText("Zoom 2.0×");
  await page.getByRole("button", { name: "Reset view" }).click();
  await expect(page.locator(".cube-zoom")).toHaveText("");
});

test("the twin records 2 and 6 can each be selected", async ({ page }) => {
  for (const row of [6, 2]) {
    const p = await centreOf(option(page, row));
    await page.mouse.click(p.x, p.y);
    await expect(inspectorRow(page)).toHaveText(`Row ${row}`);
  }
});

test("a model change relabels marks in place; the flat view shows the same selection", async ({ page }) => {
  const at = await option(page, 4).getAttribute("transform");
  await page.locator("#model-select").selectOption("rf_3");
  await expect(option(page, 4)).toHaveAttribute("aria-label", /predicted Normal/);
  await expect(cube(page).locator(".mark.is-suspicious")).toHaveCount(3);
  expect(await option(page, 4).getAttribute("transform")).toBe(at);

  await cube(page).focus();
  await page.keyboard.press("ArrowDown");
  await expect(inspectorRow(page)).toHaveText("Row 3");
  await page.locator(".field-mode button", { hasText: "Flat" }).click();
  await expect(cube(page)).toHaveCount(0);
  const flat = page.locator(".field-stage[role=listbox]");
  await expect(flat).toHaveAttribute("aria-label", /^Prediction field:/);
  await expect(flat).toHaveAttribute("aria-activedescendant", /-3$/);
  await expect(inspectorRow(page)).toHaveText("Row 3");
  await page.locator(".field-mode button", { hasText: "3-D" }).click();
  await expect(cube(page)).toHaveAttribute("aria-activedescendant", /-3$/);
});

test("the 400-record sample: crowded spots open a list of the records there", async ({ page }) => {
  await page.locator("#dataset-select").selectOption("sample");
  await expect(cube(page).locator("[role=option]")).toHaveCount(400);
  await expect(page.locator(".field-caption")).toContainText("345 distinct points");
  // Find two records drawn at exactly the same place and click there.
  const spot = await page.evaluate(() => {
    const seen = new Map();
    for (const mark of document.querySelectorAll(".cube-stage [role=option]")) {
      const key = mark.getAttribute("transform").replace(/ scale.*/, "");
      if (seen.has(key)) {
        const box = mark.querySelector(".shape").getBoundingClientRect();
        return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
      }
      seen.set(key, mark);
    }
    return null;
  });
  expect(spot).not.toBeNull();
  await page.mouse.click(spot.x, spot.y);
  const picker = page.getByRole("dialog", { name: /records at this spot/ });
  await expect(picker).toBeVisible();
  const choice = picker.getByRole("button").nth(1);
  const row = (await choice.textContent()).match(/Row (\d+)/)[1];
  await choice.click();
  await expect(picker).toHaveCount(0);
  await expect(inspectorRow(page)).toHaveText(`Row ${row}`);
  // Escape closes the list and returns focus to the field.
  await page.mouse.click(spot.x, spot.y);
  await expect(picker).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(picker).toHaveCount(0);
  await expect(cube(page)).toBeFocused();
});

test("if the 3-D view fails to draw, the flat view is shown instead", async ({ page }) => {
  // Make the 3-D view's first browser call fail, as an unusual browser might.
  await page.addInitScript(() => {
    const real = window.matchMedia.bind(window);
    window.matchMedia = (query) => {
      if (query.includes("reduced-motion") && location.hash.startsWith("#/overview")) throw new Error("test: no 3-D");
      return real(query);
    };
  });
  await page.reload();
  await expect(page.locator(".field-stage[role=listbox]")).toHaveAttribute("aria-label", /^Prediction field:/);
  await expect(page.getByRole("status").filter({ hasText: "couldn't be drawn" })).toBeVisible();
  await expect(cube(page)).toHaveCount(0);
  // The rest of the page still works.
  await page.locator(".field-stage[role=listbox]").focus();
  await page.keyboard.press("ArrowRight");
  await expect(inspectorRow(page)).toHaveText("Row 3");
  // React reports the caught error once; nothing else went wrong.
  expect(page.errors.every((e) => e.includes("test: no 3-D"))).toBe(true);
  page.errors.length = 0;
});
