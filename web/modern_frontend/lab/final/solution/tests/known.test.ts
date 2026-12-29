// 能在 v1 上跑的測試，放在自己的檔案：匯入了新模組的檔案在 v1 上連載入都會失敗，證明不了什麼。
import { afterEach, expect, test, vi } from "vitest";
import { getBookings } from "@app/api.ts";
import { formatDate } from "@app/format.ts";

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

test("人在洛杉磯，日期也是 2 日", () => {
  vi.stubEnv("TZ", "America/Los_Angeles");
  expect(new Date("2026-12-02").getDate()).toBe(1); // 先確認時區真的換了
  expect(formatDate("2026-12-02")).toContain("2日");
});
test("看不懂的預約不放進畫面，也不能悄悄少一筆", async () => {
  const good = { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "yijun", bookedFor: null, version: 1 };
  vi.stubGlobal("fetch", async () => Response.json([good, { ...good, id: 7, start: null }]));
  expect(await getBookings("2026-12-03", new AbortController().signal)).toEqual({ rows: [good], unreadable: 1 });
});
