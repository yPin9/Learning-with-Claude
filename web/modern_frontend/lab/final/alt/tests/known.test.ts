import { afterEach, expect, test, vi } from "vitest";
import { formatDate } from "@app/format.ts";

afterEach(() => vi.unstubAllEnvs());
test.each(["America/Los_Angeles", "Asia/Taipei", "Pacific/Kiritimati"])("在 %s 打開，日期都是 2 日", (zone) => {
  vi.stubEnv("TZ", zone);
  expect(formatDate("2026-12-02")).toContain("2日");
});
