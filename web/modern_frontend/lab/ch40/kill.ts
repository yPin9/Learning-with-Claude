// 發布了壞的 service worker，怎麼救。每一列是一個使用者，重新整理三次，每次停 3.5 秒。箭頭代表停留期間畫面自己換了。
import type { Browser, Page } from "@playwright/test";
import { withBrowser } from "../tools/stage.ts";
import { worker } from "./pwa.ts";
import { settled, site, type Site } from "./site.ts";

const page1 = '<!doctype html><meta charset="utf-8"><p id="v">舊首頁</p><script>navigator.serviceWorker.register("/sw.js")</script>';
const page2 = page1.replace("舊首頁", "新首頁");
const STUCK = `// 首頁永遠從快取拿，而且沒有任何更新的辦法
self.addEventListener("install", (e) => { self.skipWaiting(); e.waitUntil(caches.open("board-old").then((c) => c.add("/"))); });
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => { if (e.request.mode === "navigate") e.respondWith(caches.match("/")); });`;
const CRASH = `// 處理請求時丟出例外
self.addEventListener("install", () => { self.skipWaiting(); });
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => e.respondWith((async () => { throw new Error("寫錯了"); })()));`;

const seen = async (page: Page) => (await page.locator("#v").count()) ? page.locator("#v").innerText() : "瀏覽器的錯誤頁";
type Row = [name: string, bad: string, fix: (s: Site) => void, stay?: number];
const off = (s: Site) => { s.put("index.html", page2.replace(/<script>.*/, "")); s.put("sw.js", worker("off")); };
const ROWS: Row[] = [
  ["首頁卡住：只發布新首頁", STUCK, (s) => s.put("index.html", page2)],
  ["首頁卡住：把 sw.js 從伺服器刪掉", STUCK, (s) => { s.put("index.html", page2); s.remove("sw.js"); }],
  ["首頁卡住：改名成 sw-v2.js", STUCK, (s) => { s.put("index.html", page2.replace("sw.js", "sw-v2.js")); s.put("sw-v2.js", worker("off")); }],
  ["首頁卡住：同一個網址發布 off.ts", STUCK, off],
  ["同上，但每次只停 0.4 秒就再重新整理", STUCK, off, 400],
  ["請求全部失敗：只發布新首頁", CRASH, (s) => s.put("index.html", page2)],
  ["請求全部失敗：同一個網址發布 off.ts", CRASH, off],
];
async function rescue(browser: Browser, [name, bad, fix, stay = 3500]: Row): Promise<string> {
  const s = await site({ "index.html": page1, "sw.js": bad }), context = await browser.newContext();
  try {
    const page = await context.newPage();
    await page.goto(s.url);
    await page.evaluate(async () => { await navigator.serviceWorker.ready; }); // 機器忙的時候，註冊可能還沒開始
    await settled(page);
    fix(s);
    const looks: string[] = [];
    for (let i = 0; i < 3; i++) {
      await page.goto(s.url).catch(() => {}); // 壞掉的 service worker 會讓換頁失敗
      const at = await seen(page);
      await page.waitForTimeout(stay); // 換頁之後瀏覽器才在背景檢查新版
      const later = await seen(page);
      looks.push(at === later ? at : `${at}→${later}`);
    }
    const left = page.url().startsWith("http") && !looks[2]!.startsWith("瀏覽器") ? await page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length) : "看不到";
    return [name, ...looks, left].join("｜");
  } finally { await context.close(); await s.close(); }
}
console.log("做法｜重新整理第 1 次｜第 2 次｜第 3 次｜剩幾個 service worker");
await withBrowser(async (browser) => { for (const row of await Promise.all(ROWS.map((r) => rescue(browser, r)))) console.log(row); });
