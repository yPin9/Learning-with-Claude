import type { Page } from "@playwright/test";
import { expect, test } from "../fixtures.ts";

async function fill(page: Page) {
  await page.goto("/?date=2026-12-03");
  await page.getByRole("button", { name: "seoul 10:00" }).click();
  await page.getByLabel("主旨").fill("新人訓練");
}
const send = (page: Page) => page.getByRole("button", { name: "送出" }).click();
const mine = (page: Page) => page.getByRole("listitem").filter({ hasText: "新人訓練" });

test("閘道回 503：內容還在，再按一次就成功", async ({ page }) => {
  await page.route("**/api/bookings", (r) => r.fulfill({ status: 503, contentType: "text/html", body: "<h1>503</h1>" }), { times: 1 });
  await fill(page);
  await send(page);
  await expect(page.getByText("連不上伺服器")).toBeVisible();
  await expect(page.getByLabel("主旨")).toHaveValue("新人訓練");
  await send(page);
  await expect(page.getByText("訂好了")).toBeVisible();
});

test("後端訂好了，回應在路上遺失：再按一次也只有一筆", async ({ page, server }) => {
  await page.route("**/api/bookings", async (r) => { await r.fetch(); await r.abort(); }, { times: 1 });
  await fill(page);
  await send(page);
  await expect(page.getByText("連不上伺服器")).toBeVisible();
  await expect(mine(page)).toHaveCount(1); // 即時連線把真相帶回來
  await send(page);
  await expect(page.getByText("10:00–11:00 已經有人訂了")).toBeVisible();
  await expect(mine(page)).toHaveCount(1);
  expect(server.calls.filter((c) => c.method === "POST").map((c) => c.status)).toEqual([201, 409]);
});

test("即時連線斷了：會自己接回來，之後的變動看得到", async ({ page, server, request }) => {
  await page.goto("/?date=2026-12-03");
  await expect.poll(() => server.live()).toBe(1);
  server.dropLive();
  await expect.poll(() => server.calls.filter((c) => c.path === "/api/events").length).toBe(2);
  await request.post("/api/bookings", { data: { room: "seoul", title: "新人訓練", date: "2026-12-03", start: "10:00", end: "11:00" } });
  await expect(mine(page)).toBeVisible();
});
