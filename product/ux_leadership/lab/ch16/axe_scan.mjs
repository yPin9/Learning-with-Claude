// 自動掃描找得到哪些？對五個頁面加兩個「要操作才會出現」的狀態跑 axe，只列規則，不列位置。
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const require = createRequire(import.meta.url);
const srv = await start({ latency: 800 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
const scan = async (name) => {
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const r = await page.evaluate(() => axe.run());
  console.log(`  ${name}：${r.violations.map((v) => `${v.id}×${v.nodes.length}`).join("、") || "0 違規"}`);
};
console.log("[五個頁面]");
const names = { "/": "首頁", "/rooms.html": "空間檢索", "/book.html": "登記作業", "/mine.html": "個人單據", "/upgrade.html": "方案維護" };
for (const [p, n] of Object.entries(names)) { await page.goto(srv.url + p); await page.waitForTimeout(300); await scan(n); }

console.log("[UX-02 的現場] 送出後 300 ms，畫面沒有任何變化");
await page.goto(srv.url + "/book.html");
await page.click("#room"); await page.click('#room li[data-v="taipei"]');
for (const [k, v] of Object.entries({ title: "測試", date: "2026/12/07", start: "10:00", end: "11:00", attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論" })) await page.fill(`[name=${k}]`, v);
await page.click("#submit"); await page.waitForTimeout(300); await scan("等待中");
await page.waitForFunction(() => document.querySelector("#msg").textContent);

console.log("[UX-18 的現場] 把預約刪光，清單一片空白");
for (const b of await (await page.request.get(srv.url + "/api/bookings?owner=alice")).json()) await page.request.delete(`${srv.url}/api/bookings/${b.id}?user=alice`);
await page.goto(srv.url + "/mine.html"); await page.waitForTimeout(300); await scan("空清單");
await browser.close();
await srv.close();
