// 每一種出錯方式，誰收得到？左欄是「只聽 window 的 error 與 unhandledrejection、React 用預設值」，右欄是本章的回報器。
import http from "node:http";
import type { AddressInfo } from "node:net";
import { buildApp } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import { events } from "./receive.ts";

const other = http.createServer((req, res) => { // 別的網域：同一支會壞的腳本，一個網址帶 CORS 標頭，一個沒有
  res.writeHead(200, { "content-type": "text/javascript", ...(req.url === "/cors.js" ? { "access-control-allow-origin": "*" } : {}) });
  res.end('setTimeout(function widget() { throw new Error("客服視窗壞掉"); });');
});
await new Promise<void>((r) => { other.listen(0, "127.0.0.1", r); });
const from = `http://127.0.0.1:${(other.address() as AddressInfo).port}`;
const WATCH = `globalThis.seen = [];
addEventListener("error", (e) => seen.push("error：" + e.message + "（" + (e.error ? "有" : "沒有") + "錯誤物件）"));
addEventListener("unhandledrejection", (e) => seen.push("unhandledrejection：" + e.reason?.message));`;
const names = ["渲染時丟出", "渲染時丟出而且有錯誤邊界", "事件處理函式", "計時器", "忘記接的 Promise", "丟出字串", "後端回 404", "圖片載入失敗", "try／catch 之後只印出來", "水合時對不起來", "別的網域的腳本"];
const built = await buildApp({ root: "ch42/page", overlays: ["ch42/app"] });
try {
  await stage({ built, open: null, init: WATCH }, async ({ page, server, url }) => {
    console.log("出錯的方式｜只聽 window｜本章的回報器");
    for (const name of names) {
      await page.goto(`${url}/?bare`); await page.waitForFunction("globalThis.run && document.querySelector('button')");
      await page.evaluate(([n, a]) => (globalThis as unknown as { run(n: string, a: string): void }).run(n!, a!), [name, `${from}/plain.js`]);
      await page.waitForTimeout(150);
      const plain = await page.evaluate(() => (globalThis as unknown as { seen: string[] }).seen);
      await page.goto(`${url}/`); await page.waitForFunction("globalThis.run && document.querySelector('button')");
      server.reports.length = 0;
      await page.evaluate(([n, a]) => (globalThis as unknown as { run(n: string, a: string): void }).run(n!, a!), [name, `${from}/plain.js`]);
      await page.waitForTimeout(150);
      await page.goto("about:blank"); // 離開頁面，觸發送出
      for (let i = 0; i < 6 && !server.reports.length; i++) await new Promise((r) => setTimeout(r, 50));
      console.log(`${name}｜${plain.join("；") || "收不到"}｜${events(server.reports).map((e) => `${e.kind}：${e.message}`).join("；") || "收不到"}`);
    }
    console.log("-- 別的網域的腳本，要兩邊都設定才看得到內容");
    for (const [label, file, cors] of [["都沒設", "plain.js", false], ["只有標籤加 crossorigin", "plain.js", true], ["只有對方送標頭", "cors.js", false], ["兩邊都設", "cors.js", true]] as const) {
      await page.goto(`${url}/?bare`);
      await page.evaluate(([src, on]) => new Promise((r) => { const s = document.createElement("script"); if (on) s.crossOrigin = "anonymous"; s.onload = s.onerror = r; s.src = src; document.body.append(s); }), [`${from}/${file}`, cors] as const);
      await page.waitForTimeout(100);
      console.log(`${label}｜${(await page.evaluate(() => (globalThis as unknown as { seen: string[] }).seen)).join("；") || "腳本根本沒有執行"}`);
    }
  });
} finally { built.cleanup(); other.closeAllConnections(); other.close(); }
