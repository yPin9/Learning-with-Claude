// 三個寫壞的測試，各有「原本」與「修好」兩個版本，每個版本 20 次。
import type { Page } from "@playwright/test";
import { expect, test } from "../fixtures.ts";

/** 每一次給不同的延遲，但每回執行都是同樣的 20 個值，方便對照。 */
const vary = (i: number, max: number) => ((i * 7919 + 13) % 101) / 100 * max;
function twenty(name: string, max: number, body: (page: Page) => Promise<void>) {
  for (let i = 1; i <= 20; i++) test.describe(`第 ${i} 次`, () => {
    test.use({ backend: { latency: (_m, p) => (p.includes("/api/bookings?") ? vary(i, max) : 0) } });
    test(name, async ({ page }) => body(page));
  });
}

twenty("沒有等對東西｜原本", 220, async (page) => {
  await page.goto("/");
  await page.waitForTimeout(150);
  expect(await page.getByRole("listitem").count()).toBe(1);
});
twenty("沒有等對東西｜修好", 220, async (page) => {
  await page.goto("/");
  await expect(page.getByRole("listitem")).toHaveCount(1);
});

const items = (page: Page) => page.getByRole("listitem");
twenty("太晚開始聽｜原本", 60, async (page) => {
  await page.goto("/");
  await expect(items(page)).toHaveCount(1);
  await page.getByRole("button", { name: "後一天" }).click();
  await page.waitForResponse(/date=2026-12-03/, { timeout: 500 });
  await expect(items(page)).toHaveCount(2);
});
twenty("太晚開始聽｜修好", 60, async (page) => {
  await page.goto("/");
  await expect(items(page)).toHaveCount(1);
  await page.getByRole("button", { name: "後一天" }).click();
  await expect(items(page)).toHaveCount(2);
});

async function bookAndCancel(page: Page, url: string) {
  await page.goto(url);
  await page.getByRole("button", { name: "seoul 10:00" }).click();
  await page.getByLabel("主旨").fill("新人訓練");
  await page.getByRole("button", { name: "送出" }).click();
  await expect(page.getByText("訂好了")).toBeVisible();
  const item = items(page).filter({ hasText: "新人訓練" });
  await item.getByRole("button", { name: "取消" }).click(); // 有把自己的資料收乾淨
  await expect(item).toHaveCount(0);
}
twenty("共用一份資料｜原本", 0, (page) => bookAndCancel(page, `${process.env.SHARED_URL}/?date=2026-12-03`)); // flaky.ts 開的同一台後端
twenty("共用一份資料｜修好", 0, (page) => bookAndCancel(page, "/?date=2026-12-03")); // 自己的後端
