// 一個可以隨時換內容的小網站：put() 就是「發布」，remove() 就是把檔案從伺服器拿掉。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { BrowserContext, Page } from "@playwright/test";
import { start, type Running } from "../server/api.ts";
import { withBrowser } from "../tools/stage.ts";

export type Site = { url: string; put: (name: string, text: string) => void; remove: (name: string) => void; close: () => Promise<void> };
export async function site(files: Record<string, string>, seen?: (path: string) => void): Promise<Site> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ch40-"));
  const put = (name: string, text: string) => fs.writeFileSync(path.join(dir, name), text);
  for (const [name, text] of Object.entries(files)) put(name, text);
  const server: Running = await start({ publicDir: dir, handler: (req) => { seen?.(req.url ?? ""); return false; } });
  return {
    url: server.url, put, remove: (name) => fs.rmSync(path.join(dir, name)),
    close: async () => { await server.close(); fs.rmSync(dir, { recursive: true, force: true }); },
  };
}
/** 每個情境一個全新的使用者（獨立的 context，快取與 service worker 都是空的）。 */
export async function visitor(files: Record<string, string>, fn: (s: { site: Site; page: Page; context: BrowserContext }) => Promise<void>, seen?: (path: string) => void): Promise<void> {
  const s = await site(files, seen);
  try {
    await withBrowser(async (browser) => {
      const context = await browser.newContext();
      context.setDefaultTimeout(8000);
      await fn({ site: s, context, page: await context.newPage() });
    });
  } finally { await s.close(); }
}
/** 等到新下載的 service worker 停在某個狀態（安裝完、等待中、已上場）。 */
export const settled = (page: Page) => page.evaluate(async () => {
  let r = await navigator.serviceWorker.getRegistration();
  for (let i = 0; i < 50 && !r; i++) { await new Promise((ok) => setTimeout(ok, 20)); r = await navigator.serviceWorker.getRegistration(); } // 機器忙的時候，註冊可能還沒開始
  if (!r) return "沒有註冊";
  await r.update().catch(() => {}); // 換頁引發的檢查在背景做，這裡再問一次並等它結束
  for (let i = 0; i < 100 && (r.installing || r.active?.state === "activating"); i++) await new Promise((ok) => setTimeout(ok, 20));
  return r.waiting ? "新版在等待" : r.active ? "只有一版" : "沒有";
});
