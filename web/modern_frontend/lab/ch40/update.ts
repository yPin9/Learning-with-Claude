// 發布新版之後，還開著的舊分頁會怎樣。先用小網站比三種做法，再看排程板的更新提示。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { Plugin } from "vite";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { STACK } from "./offline.ts";
import { pwa } from "./pwa.ts";
import { settled, visitor } from "./site.ts";

const html = (v: number, sw: boolean) => `<!doctype html><meta charset="utf-8"><button onclick="import('/report-v${v}.js').then((m) => out.textContent = m.text, () => out.textContent = '載入失敗')">報表</button><p id="out"></p>${sw ? '<script>navigator.serviceWorker.register("/sw.js")</script>' : ""}`;
const worker = (v: number, skip: boolean) => `
const CACHE = "site-v${v}";
self.addEventListener("install", (e) => { ${skip ? "self.skipWaiting();" : ""} e.waitUntil(caches.open(CACHE).then((c) => c.addAll(["/", "/report-v${v}.js"]))); });
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((all) => Promise.all(all.filter((n) => n !== CACHE).map((n) => caches.delete(n))))));
self.addEventListener("fetch", (e) => e.respondWith(caches.match(e.request).then((r) => r ?? fetch(e.request))));`;

console.log("舊分頁開著，發布第 2 版並刪掉第 1 版的檔案，然後才按「報表」：");
for (const [name, sw, skip] of [["沒有 service worker", false, false], ["新版一裝好就上場（skipWaiting）", true, true], ["新版等舊分頁關掉", true, false]] as const) {
  const first: Record<string, string> = { "index.html": html(1, sw), "report-v1.js": 'export const text = "第 1 版的報表"' };
  if (sw) first["sw.js"] = worker(1, skip);
  await visitor(first, async ({ site, page }) => {
    await page.goto(site.url);
    if (sw) { await settled(page); await page.reload(); }
    site.put("index.html", html(2, sw)); site.put("report-v2.js", 'export const text = "第 2 版的報表"'); site.remove("report-v1.js");
    if (sw) { site.put("sw.js", worker(2, skip)); await settled(page); }
    await page.locator("button").click();
    await page.waitForFunction(() => document.querySelector("#out")!.textContent !== "");
    console.log(`  ${name}：${await page.locator("#out").innerText()}`);
  });
}

console.log("排程板：開兩個分頁，其中一個表單打到一半，這時發布新版");
const next: Plugin = { name: "v2", transform: (code, id) => (id.endsWith("Header.tsx") ? code.replace("排程板", "排程板（新版）") : undefined), enforce: "pre" };
const v1 = await buildApp({ overlays: [...STACK, "ch40/app"], plugins: [pwa()] }), v2 = await buildApp({ overlays: [...STACK, "ch40/app"], plugins: [next, pwa()] });
const live = fs.mkdtempSync(path.join(os.tmpdir(), "ch40-live-"));
const publish = (from: string) => { fs.rmSync(live, { recursive: true, force: true }); fs.cpSync(from, live, { recursive: true }); };
publish(v1.dir);
const server = await start({ publicDir: live });
try {
  await withBrowser(async (browser) => {
    const context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei" });
    context.setDefaultTimeout(8000);
    const one = await context.newPage(), two = await context.newPage();
    await one.goto(server.url);
    await one.evaluate(() => navigator.serviceWorker.ready);
    await one.reload();
    await two.goto(server.url);
    await two.locator("#title").fill("打到一半的主旨");
    check("沒有發布新版時，不出現提示", (await settled(one)) === "只有一版" && (await one.locator("#update").count()) === 0);
    publish(v2.dir);
    await settled(one); // 等同一小時一次的檢查
    await one.locator("#update").click();
    await one.locator("h1", { hasText: "新版" }).waitFor();
    check("按下更新的分頁換成新版", true, await one.locator("h1").innerText());
    await two.locator("#update").waitFor();
    check("另一個分頁沒有被強迫重載", (await two.locator("#title").inputValue()) === "打到一半的主旨", `還是「${await two.locator("h1").innerText()}」，表單內容還在`);
    await two.locator("#update").click();
    await two.locator("h1", { hasText: "新版" }).waitFor();
    check("它自己按了才換", true, await two.locator("h1").innerText());
    check("舊版的快取清掉了", (await one.evaluate(() => caches.keys())).filter((n) => n.startsWith("board-shell-")).length === 1);
  });
} finally { await server.close(); v1.cleanup(); v2.cleanup(); fs.rmSync(live, { recursive: true, force: true }); }
finish();
