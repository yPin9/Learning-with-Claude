// 連續打 6 個字，清單每一列故意花 1 毫秒。看按鍵多久反應、清單總共做了多少工。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

type Row = { worst: number; total: number; started: number; done: number; rows: number };
const ms = (n: number) => (n < 100 ? "不到 0.1 秒" : `約 ${(n / 1000).toFixed(1)} 秒`), hundred = (n: number) => `約 ${Math.round(n / 100) * 100}`; // 每次略有出入，只印量級
const got: Record<string, Row> = {};
const one: Record<string, number> = {};
const built = await buildApp({ root: "ch28" });
try {
  console.log("寫法｜最慢的一次按鍵｜全部打完到清單正確｜List 開始｜提交｜中途放棄｜Row 執行");
  for (const [how, name] of [["direct", "直接更新"], ["deferred", "useDeferredValue"], ["transition", "startTransition"], ["nomemo", "useDeferredValue，清單沒包 memo"]] as const) {
    await stage({ built, open: `/search?how=${how}` }, async ({ page }) => {
      const input = page.locator("input");
      await input.focus();
      await page.waitForTimeout(200);
      await page.evaluate(() => {
        globalThis.__n = {}; globalThis.__log = [];
        const w = globalThis as unknown as { __keys: number[]; __start: number; __end: number }; // 量測用的欄位，只放在這一頁
        w.__keys = []; w.__start = 0;
        // 從手指按下（event.timeStamp）到這次按鍵之後的第一次繪製
        document.querySelector("input")!.addEventListener("input", (e) => { w.__start ||= e.timeStamp; requestAnimationFrame(() => { const c = new MessageChannel(); c.port1.onmessage = () => { w.__keys.push(performance.now() - e.timeStamp); }; c.port2.postMessage(0); }); });
        new MutationObserver(() => { w.__end = performance.now(); }).observe(document.querySelector("ul")!, { childList: true, subtree: true });
      });
      const keyboard = page.keyboard;
      const typing: Promise<void>[] = [];
      for (const c of "room 0") { typing.push(keyboard.press(c === " " ? "Space" : c)); await new Promise((r) => setTimeout(r, 40)); } // 不等上一個處理完，像真的在打字
      await Promise.all(typing);
      await page.waitForTimeout(700);
      if ((await page.locator("li").count()) !== 9) throw new Error("清單沒有停在 9 間，實驗無效");
      const r = await page.evaluate(() => { const w = globalThis as unknown as { __keys: number[]; __start: number; __end: number }; return { keys: w.__keys, total: w.__end - w.__start, n: globalThis.__n }; });
      if (r.keys.length !== 6) throw new Error(`只量到 ${r.keys.length} 次按鍵`);
      const row = { worst: Math.max(...r.keys), total: r.total, started: r.n["List 開始"] ?? 0, done: r.n["List 提交"] ?? 0, rows: r.n.Row ?? 0 };
      got[how] = row;
      console.log([name, ms(row.worst), ms(row.total), row.started, row.done, row.started - row.done, hundred(row.rows)].join("｜"));
    });
  }
  console.log("-- 只打一個 r（60 列都符合），打完就停");
  for (const [how, name] of [["direct", "直接更新"], ["deferred", "useDeferredValue"]] as const) {
    await stage({ built, open: `/search?how=${how}` }, async ({ page }) => {
      await page.locator("input").focus();
      await page.waitForTimeout(200);
      await page.evaluate(() => { globalThis.__n = {}; });
      await page.keyboard.press("r");
      await page.waitForTimeout(300);
      one[how] = await page.evaluate(() => globalThis.__n.Row ?? 0);
      console.log(`${name}：Row 執行 ${one[how]} 次`);
    });
  }
} finally { built.cleanup(); }
check("直接更新會卡住按鍵，兩種並行寫法不會", got.direct!.worst > 150 && got.deferred!.worst < 100 && got.transition!.worst < 100);
check("中途放棄的次數大於 0", got.deferred!.started > got.deferred!.done && got.transition!.started > got.transition!.done);
check("清單沒包 memo，useDeferredValue 沒有用", got.nomemo!.worst > 150);
check("只打一個字，工作量一樣", one.direct === 60 && one.deferred === 60);
finish();
