import { expect, test } from "../fixtures.ts";

test("環境的錯：第一次連不上", async ({ page, server }, info) => {
  if (info.retry === 0) await server.close(); // 假裝測試環境剛好在重開
  await page.goto("/");
  await expect(page.getByRole("listitem")).toHaveCount(1);
});
test("產品的錯：第一次的畫面不對", async ({ page }, info) => {
  await page.goto(info.retry === 0 ? "/?date=2026-12-04" : "/");
  await expect(page.getByRole("listitem")).toContainText("供應商來訪");
});
