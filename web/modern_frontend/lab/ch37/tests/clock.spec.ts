import { expect, test } from "../fixtures.ts";

test.use({ now: null }); // 這一條要自己推動時鐘
test("開會前一小時開始倒數", async ({ page }) => {
  await page.clock.install({ time: "2026-12-02T15:25:00+08:00" });
  await page.goto("/");
  const item = page.getByRole("listitem").filter({ hasText: "供應商來訪" });
  await expect(item).toBeVisible();
  await expect(item).not.toContainText("分鐘開始");
  await page.clock.fastForward("10:00"); // 十分鐘，實際上一瞬間
  await expect(item).toContainText("再 55 分鐘開始");
});
