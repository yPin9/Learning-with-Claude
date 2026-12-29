import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  testMatch: "tests/**/*.spec.ts",
  globalSetup: "./global-setup.ts",
  outputDir: process.env.OUT ?? "test-results",
  fullyParallel: !process.env.WHOLE_FILES,
  workers: 4,
  timeout: 10_000,
  expect: { timeout: 2_000 },
  forbidOnly: true, // 忘了拿掉的 test.only 會讓其他測試都不跑
  retries: 0,
  reporter: "list",
  use: { locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 800 }, actionTimeout: 3_000 },
});
