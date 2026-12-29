// 依賴寫錯、每次都是新物件、把事件寫進 effect、一串 effect。每一種都數次數。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch17" });
const results: Record<string, string> = {};
try {
  console.log("-- 打 5 個字、換一天，然後有人改了預約");
  for (const [how, label] of [["lying", "依賴寫 []"], ["honest", "依賴寫 [onChange]"], ["event", "useEffectEvent"]] as const) {
    await stage({ built, open: `/?how=${how}` }, async ({ page, server }) => {
      await page.waitForTimeout(100);
      await page.locator("input").pressSequentially("tokyo", { delay: 30 });
      await page.getByRole("button", { name: "後一天" }).click();
      await page.waitForTimeout(150);
      server.push({ type: "deleted", booking: { id: 5, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "16:00", owner: "zhiming", bookedFor: null, version: 1 } });
      await page.waitForTimeout(100);
      results[how] = `開過 ${server.calls.length} 次連線，畫面是「${await page.locator("output").innerText()}」，執行「${(await page.evaluate(() => globalThis.log)).join("、")}」`;
      console.log(`${label}：${results[how]}`);
    });
  }
  console.log("-- 依賴是渲染時新建的物件，連上就更新 state，觀察 1 秒");
  const loops: number[] = [];
  for (const [path, label] of [["/loop", "物件"], ["/loop?fixed", "字串"]] as const) {
    await stage({ built, open: path }, async ({ page, server }) => {
      await page.waitForTimeout(1000);
      loops.push(server.calls.length);
      console.log(`依賴${label}：開了 ${server.calls.length > 20 ? "超過 20" : server.calls.length} 次連線`);
    });
  }
  console.log("-- 按一次送出，再把面板收合、打開");
  const posts: number[] = [];
  for (const [path, label] of [["/send", "寫在 effect"], ["/send?fixed", "寫在事件處理函式"]] as const) {
    await stage({ built, open: path }, async ({ page, server }) => {
      await page.getByRole("button", { name: "送出" }).click();
      await page.waitForTimeout(100);
      for (let i = 0; i < 2; i++) await page.getByRole("button", { name: "收合" }).click();
      await page.waitForTimeout(100);
      posts.push(server.calls.length);
      console.log(`${label}：POST ${server.calls.length} 次（${server.calls.map((c) => c.status).join("、")}）`);
    });
  }
  console.log("-- 選 19:30 之後，元件每次執行時看到的內容");
  const chain: number[] = [];
  for (const [path, label] of [["/chain", "一串 effect"], ["/chain?fixed", "渲染時算"]] as const) {
    await stage({ built, open: path }, async ({ page }) => {
      await page.waitForTimeout(50);
      await page.evaluate(() => { globalThis.log = []; });
      await page.getByRole("button").click();
      await page.waitForTimeout(100);
      const log = await page.evaluate(() => globalThis.log);
      chain.push(log.length);
      console.log(`${label}：${log.join(" → ")}`);
    });
  }
  check("說謊的依賴拿到舊日期，另外兩種正確", results.lying!.includes("12/2") && results.honest!.includes("執行「重抓 12/3") && results.event!.includes("執行「重抓 12/3"));
  check("物件依賴停不下來，字串依賴 1 次", loops[0]! > 20 && loops[1] === 1);
  check("寫在 effect 的送出會重送", posts.join() === "2,1");
  check("一串 effect 要跑 4 次，直接算 1 次", chain.join() === "4,1");
} finally { built.cleanup(); }
finish();
