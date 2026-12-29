// 同一個人四次造訪，中間發布了第二版。記下每次看到哪一版、誰在管這一頁。
import type { Page } from "@playwright/test";
import { settled, visitor } from "./site.ts";

const html = (v: number) => `<!doctype html><meta charset="utf-8"><p id="v">第 ${v} 版</p><script>navigator.serviceWorker.register("/sw.js")</script>`;
const sw = (v: number) => `
const CACHE = "site-v${v}";
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.add("/"))));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((all) => Promise.all(all.filter((n) => n !== CACHE).map((n) => caches.delete(n))))));
self.addEventListener("fetch", (e) => { if (e.request.mode === "navigate") e.respondWith(caches.open(CACHE).then((c) => c.match("/"))); });`;

async function look(page: Page, what: string) {
  const state = await settled(page);
  const controlled = await page.evaluate(() => navigator.serviceWorker.controller !== null);
  console.log(`${what}｜${await page.locator("#v").innerText()}｜${controlled ? "service worker" : "直接連網路"}｜${state}`);
}
console.log("動作｜看到｜這一頁的請求交給誰｜service worker 的狀態");
await visitor({ "index.html": html(1), "sw.js": sw(1) }, async ({ site, context, page }) => {
  await page.goto(site.url); await look(page, "第一次打開");
  await page.reload(); await look(page, "重新整理");
  site.put("index.html", html(2)); site.put("sw.js", sw(2));
  await page.reload(); await look(page, "發布第 2 版後，重新整理");
  await page.reload(); await look(page, "再重新整理");
  await page.close();
  const next = await context.newPage();
  await next.goto(site.url); await look(next, "關掉分頁，重新打開");
});
