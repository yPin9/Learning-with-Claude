// 第一次繪製到第二次繪製之間，畫面上到底是什麼？把後端放慢，直接讀出來。
import { stage } from "../tools/stage.ts";

await stage({ server: { latency: 500 } }, async ({ page }) => {
  const look = async (when: string) => {
    const date = await page.locator("#date").innerText(), rows = await page.locator(".block").allInnerTexts();
    console.log(`${when}  標題「${date}」  格子「${rows.join("、") || "空的"}」`);
  };
  await page.locator('[data-id="5"]').first().waitFor();
  await look("按之前    ");
  await page.getByRole("button", { name: "後一天" }).click();
  await page.waitForTimeout(150);
  await look("按完 150 ms");
  await page.locator('[data-id="1"]').first().waitFor();
  await look("回應到了  ");
});
