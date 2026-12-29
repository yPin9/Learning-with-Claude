// 量與時機：一千次錯誤送幾個請求？頁面正要離開、連線又全被佔住時，還送得出去嗎？取樣會漏掉什麼？
import type { Options } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { events } from "./receive.ts";

const hang: NonNullable<Options["handler"]> = (req) => req.url === "/hang"; // 收下請求但永遠不回
const built = await buildApp({ root: "ch42/page", overlays: ["ch42/app"] });
const count = (reports: unknown[]) => events(reports).reduce((n, e) => n + e.count, 0);
try {
  await stage({ built, server: { handler: hang } }, async ({ page, server, url }) => {
    await page.waitForFunction("globalThis.run");
    await page.evaluate("run('storm')");
    await page.waitForTimeout(500);
    await page.goto("about:blank"); await new Promise((r) => setTimeout(r, 200));
    check("同一個錯發生一千次", count(server.reports) === 1000 && server.reports.length <= 2, `${server.reports.length} 個請求，合計記了 ${count(server.reports)} 次`);

    server.reports.length = 0;
    for (let i = 0; i < 5; i++) {
      await page.goto(url); await page.waitForFunction("globalThis.run");
      await page.evaluate(() => { for (let k = 0; k < 6; k++) void fetch("/hang").catch(() => {}); }); // HTTP/1.1 對同一個網站最多六條連線
      await page.evaluate("run('事件處理函式')");
      await page.goto("about:blank"); // 錯誤發生後馬上離開，還沒湊滿一秒
    }
    await new Promise((r) => setTimeout(r, 300));
    check("出錯後馬上離開，六條連線也都被佔住", count(server.reports) === 5, `5 次收到 ${count(server.reports)} 次`);

    await page.goto(url);
    const [beacon, keepalive, plain] = await page.evaluate(async () => {
      const body = JSON.stringify({ a: "x".repeat(70_000) });
      const post = (keepalive: boolean) => fetch("/api/telemetry", { method: "POST", body, keepalive }).then((r) => `回應 ${r.status}`, (e: Error) => `失敗，${e.message}`);
      return [String(navigator.sendBeacon("/api/telemetry", body)), await post(true), await post(false)];
    });
    console.log(`送 70 kB：sendBeacon 回傳 ${beacon}；fetch 加 keepalive ${keepalive}；一般 fetch ${plain}`);
  });
} finally { built.cleanup(); }
console.log("遇到問題的造訪數｜只收 1% 時一次都看不到的機率｜只收 10%");
for (const n of [5, 20, 100, 500]) console.log(`${n}｜${(0.99 ** n * 100).toFixed(1)}%｜${(0.9 ** n * 100).toFixed(1)}%`);
finish();
