import { afterEach, expect, test, vi } from "vitest";
import { getBookings } from "@app/api.ts";
import { formatDate } from "@app/format.ts";

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

test("FE-12 人在洛杉磯，日期也要是 2 日", () => {
  vi.stubEnv("TZ", "America/Los_Angeles");
  expect(new Date("2026-12-02").getDate()).toBe(1); // 先確認時區真的換了，否則下一行是白測
  expect(formatDate("2026-12-02")).toContain("2日");
});

test("FE-05 開始時間是 null 的預約，不能放進來", async () => {
  const good = { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "yijun", bookedFor: null, version: 1 };
  vi.stubGlobal("fetch", async () => Response.json([good, { ...good, id: 7, start: null }]));
  vi.spyOn(console, "warn").mockImplementation(() => {});
  expect(await getBookings("2026-12-03")).toEqual([good]);
});
