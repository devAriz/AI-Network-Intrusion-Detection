import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./browser",
  workers: 1,
  timeout: 180000,
  expect: { timeout: 60000 },
  reporter: "list",
  outputDir: "../.verification/browser",
  use: {
    baseURL: process.env.NIDS_URL || "http://127.0.0.1:8765",
    channel: process.env.NIDS_BROWSER || "msedge",
    viewport: { width: 1440, height: 940 },
    reducedMotion: "reduce",
    screenshot: "only-on-failure",
  },
});
