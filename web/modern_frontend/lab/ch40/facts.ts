// 三件容易猜錯的事：能不能安裝和 service worker 有沒有關係、存了多少、整包被清掉之後會怎樣。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, type CDPSession } from "@playwright/test";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { STACK } from "./offline.ts";
import { pwa } from "./pwa.ts";

const built = await buildApp({ overlays: [...STACK, "ch40/app"], plugins: [pwa()] }), server = await start({ publicDir: built.dir });
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "ch40-profile-"));
const missing = async (cdp: CDPSession) => (await cdp.send("Page.getInstallabilityErrors")).installabilityErrors.map((e) => e.errorId);
/** 平常用的精簡版瀏覽器不檢查安裝條件，無痕視窗也不能安裝，所以這裡用完整的 Chromium 加上真的設定檔。 */
const open = async (name: string, serviceWorkers: "allow" | "block") => {
  const context = await chromium.launchPersistentContext(path.join(profile, name), { channel: "chromium", locale: "zh-TW", timezoneId: "Asia/Taipei", serviceWorkers });
  const page = await context.newPage();
  await page.goto(server.url);
  await page.locator(".block").first().waitFor();
  return { context, page, cdp: await context.newCDPSession(page) };
};
try {
  const a = await open("a", "block");
  const none = await missing(a.cdp);
  await a.page.evaluate(() => document.querySelector('link[rel="manifest"]')!.remove());
  const bare = await missing(a.cdp);
  check("沒有 service worker 也符合安裝條件", none.length === 0 && bare.includes("no-manifest"), `缺的項目 ${none.length} 個；拿掉 manifest 後缺 ${bare.join("、")}`);
  await a.context.close();

  const b = await open("b", "allow");
  await b.page.evaluate(() => navigator.serviceWorker.ready);
  const stored = await b.page.evaluate(async () => ({ usage: (await navigator.storage.estimate()).usage ?? 0, kept: await navigator.storage.persisted() }));
  if (!stored.usage) throw new Error("沒有存到任何東西");
  console.log(`這個網站存了約 ${Math.round(stored.usage / 1e5) / 10} MB；保證不被清掉：${stored.kept ? "是" : "否"}`);
  await b.cdp.send("Storage.clearDataForOrigin", { origin: server.url, storageTypes: "indexeddb,cache_storage,service_workers" });
  await b.page.reload();
  await b.page.locator(".block").first().waitFor();
  check("本機資料整包清掉，有網路就照常", (await b.page.locator("#source").innerText()) === "", `${await b.page.locator(".block").count()} 筆預約`);
  await b.context.close();
} finally { await server.close(); built.cleanup(); fs.rmSync(profile, { recursive: true, force: true }); }
finish();
