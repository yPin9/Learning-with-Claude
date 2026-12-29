// 測試寫得沒問題，不穩定的是產品（FE-01：慢的舊回應蓋掉新的）。
import { expect, test } from "../fixtures.ts";

/** 12/3 的回應每四次有一次很慢。重試時會輪到別的次序，就像真的網路。 */
const slow = (n: number) => (n % 4 === 0 ? 300 : 10);
let retry = 0;
test.beforeEach(() => { retry = test.info().retry; });

for (let i = 0; i < 20; i++) test.describe(`第 ${i + 1} 次`, () => {
  test.use({ backend: { latency: (_m, p) => (p.includes("12-03") ? slow(i + retry) : p.includes("12-04") ? 60 : 0) } });

  test("連按兩次後一天，看到的是 12/4", async ({ page }) => {
    let flying = 0;
    const api = (r: { url(): string }) => r.url().includes("/api/bookings?");
    page.on("request", (r) => { if (api(r)) flying++; });
    for (const e of ["requestfinished", "requestfailed"] as const) page.on(e as "requestfinished", (r) => { if (api(r)) flying--; }); // 兩個事件的參數相同
    await page.goto("/");
    await expect(page.getByRole("listitem")).toHaveCount(1);
    const next = page.getByRole("button", { name: "後一天" });
    await next.click();
    await next.click();
    await expect(page.locator("[data-date='2026-12-04']")).toBeVisible();
    await expect.poll(() => flying).toBe(0); // 等到沒有請求還在路上，才看最後的畫面
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => setTimeout(r))));
    await expect(page.getByRole("listitem")).toHaveText([/設計評審/]);
  });
});
