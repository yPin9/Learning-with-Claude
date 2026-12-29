// 什麼時候渲染、誰跟著渲染、什麼時候可以跳過。全部數次數，正式版與開發版各跑需要的部分。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";

type Page = Stage["page"];
const click = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).click();
/** 清空紀錄、執行動作、等它安靜下來，回傳這段期間發生的事。 */
async function during(page: Page, action: () => Promise<unknown>): Promise<string[]> {
  await page.evaluate(() => { globalThis.log = []; });
  await action();
  await page.waitForTimeout(80);
  return page.evaluate(() => globalThis.log);
}
const tally = (log: string[]) => [...Map.groupBy(log, (x) => x)].map(([k, v]) => `${k} ${v.length}`).join("、") || "沒有任何元件執行";

const batch: Record<string, number> = {}, bail: string[] = [], mounted: string[] = [];
const built = await buildApp({ root: "ch15/page" });
const dev = await buildApp({ root: "ch15/page", mode: "development" });
try {
  await stage({ built, open: null }, async ({ page, url, errors }) => {
    console.log("-- 批次更新（正式版）");
    for (const name of ["值 ×3", "函式 ×3", "兩個 state", "await 前後", "flushSync ×3", "排在微任務", "練習 1"]) {
      await page.goto(`${url}/batch`);
      const log = await during(page, () => click(page, name));
      batch[name] = log.filter((x) => x === "提交").length;
      console.log(`${name}\n  ${log.join(" → ")}`);
    }
    console.log("-- 誰跟著渲染（正式版）");
    await page.goto(`${url}/bail`);
    const text = () => page.locator("output").innerText();
    for (const name of ["設成 0", "設成 1", "設成 1", "設成 1", "孩子更新自己", "外殼更新", "內容相同的新陣列", "就地 push", "設成 0"]) {
      const log = await during(page, async () => {
        await page.evaluate(() => {
          const w = globalThis as { changes?: number; watch?: MutationObserver };
          w.changes = 0; w.watch?.disconnect();
          w.watch = new MutationObserver((list) => { w.changes! += list.length; });
          w.watch.observe(document.getElementById("root")!, { subtree: true, childList: true, characterData: true, attributes: true });
        });
        await click(page, name);
      });
      const changes = await page.evaluate(() => (globalThis as { changes?: number }).changes);
      bail.push(tally(log));
      console.log(`${name}：${tally(log)}；DOM 改 ${changes} 處；畫面「${await text()}」`);
    }
    if (errors.length) throw new Error(errors.join("\n"));
  });
  console.log("-- StrictMode");
  for (const [mode, b] of [["正式版", built], ["開發版", dev]] as const) for (const strict of ["", "?strict"]) {
    await stage({ built: b, open: null }, async ({ page, url }) => {
      const label = `${mode}${strict ? "＋StrictMode" : ""}`;
      await page.goto(`${url}/lifecycle${strict}`);
      await page.waitForTimeout(80);
      const first = await page.evaluate(() => globalThis.log);
      const again = await during(page, () => page.getByRole("button").click());
      mounted.push(tally(first));
      console.log(`${label}\n  掛上：${tally(first)}\n  點擊：${tally(again)}`);
      await page.goto(`${url}/impure${strict}`);
      const before = await page.locator("li").allInnerTexts();
      await click(page, "重畫");
      console.log(`  不純的元件：${before.join("、")}；重畫一次後共 ${await page.locator("li").count()} 項`);
    });
  }
} finally { built.cleanup(); dev.cleanup(); }
check("同一個處理函式只提交一次，await 切成兩次，flushSync 每次都提交", JSON.stringify(Object.values(batch)) === "[1,1,1,2,3,1,1]");
check("設成同樣的值：第一次多跑一個元件，第二次完全跳過", bail[2] === "父元件 1" && bail[3] === "沒有任何元件執行");
check("只有開發版加上 StrictMode 會多叫一次", mounted[0] === mounted[1] && mounted[1] === mounted[2] && mounted[3] !== mounted[2]);
finish();
