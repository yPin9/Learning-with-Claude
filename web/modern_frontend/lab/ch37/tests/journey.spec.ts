import { expect, test } from "../fixtures.ts";

test("訂房旅程：訂、重新整理、另一個分頁看得到、取消", async ({ page, context }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "後一天" }).click();
  await page.getByRole("button", { name: "seoul 10:00" }).click();
  await page.getByLabel("主旨").fill("新人訓練");
  await page.getByRole("button", { name: "送出" }).click();
  await expect(page.getByText("訂好了")).toBeVisible();

  const mine = page.getByRole("listitem").filter({ hasText: "10:00–11:00 新人訓練" });
  await page.reload();
  await expect(mine).toBeVisible(); // 日期留在 12/3，資料真的存進後端

  const other = await context.newPage();
  await other.goto("/?date=2026-12-03");
  const block = other.locator("[data-room=seoul]").getByText("新人訓練");
  await expect(block).toBeVisible();

  await mine.getByRole("button", { name: "取消" }).click();
  await expect(mine).toBeHidden();
  await expect(block).toBeHidden(); // 沒有人按重新整理
});
