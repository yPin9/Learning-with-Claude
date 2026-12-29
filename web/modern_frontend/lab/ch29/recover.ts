// 一筆壞資料：誰壞掉、換日期後會不會好、資料修好後會不會自己好。
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { APP, BEFORE, PLAIN } from "./versions.ts";

const result: Record<string, string[]> = {};
for (const [name, overlays] of Object.entries({ "沒有邊界": BEFORE, "不會重設": PLAIN, "ch29/app": APP })) {
  await stage({ overlays, server: { seed: "dirty" } }, async ({ page, url, errors }) => {
    const seen: string[] = (result[name] = []);
    const look = async (when: string) => {
      await page.waitForTimeout(200);
      const blocks = await page.locator(".block").count(), alert = await page.locator(".failed p").allInnerTexts();
      const text = (await page.locator("#root").innerText()).trim();
      seen.push(!text ? "整頁空白" : alert.length ? alert[0]!.split("，")[0]! : `板子正常，${blocks} 筆預約`);
      console.log(`${name}｜${when}｜${seen.at(-1)}`);
    };
    await page.locator('.block[data-id="5"]').waitFor();
    await page.getByRole("button", { name: "後一天" }).click();
    await look("換到有壞資料的 12/3");
    if (seen[0] === "整頁空白") return;
    await page.getByRole("button", { name: "前一天" }).click();
    await look("換回 12/2");
    await page.getByRole("button", { name: "後一天" }).click();
    await look("再到 12/3");
    if (name === "ch29/app") { // 事件處理函式裡的例外：報表也讀到那筆壞資料
      const before = errors.length;
      await page.locator("#report").click();
      await page.waitForTimeout(100);
      const shown = await page.locator("#report-text").count(), alerts = await page.locator(".failed").count();
      console.log(`按「使用率報表」：報表 ${shown} 份，出錯的區塊仍是 ${alerts} 塊，主控台多了 ${errors.length - before} 個錯誤`);
      check("事件處理函式的例外，邊界接不到，畫面也沒有任何反應", shown === 0 && alerts === 1 && errors.length === before + 1);
    }
    const fixed = await page.request.patch(`${url}/api/bookings/7`, { headers: { "x-user": "azhe" }, data: { start: "11:00" } });
    if (!fixed.ok()) throw new Error(`修資料失敗：${fixed.status()}`);
    await look("阿哲把那筆資料修好");
  });
}
check("沒有邊界：一筆壞資料，整頁空白", result["沒有邊界"]!.join() === "整頁空白");
check("不會重設的邊界：換回好的日期、資料修好，都還是壞的", new Set(result["不會重設"]).size === 1);
check("ch29/app 換日期和資料修好都會自己恢復", result["ch29/app"]!.map((s) => s.slice(0, 2)).join() === "會議,板子,會議,板子", result["ch29/app"]!.join("、"));
finish();
