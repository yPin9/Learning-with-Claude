// 同一份資料要幾次、回頭看要不要等、切回分頁會不會重抓：全部數請求。
import type { Page } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

type Row = { open: number; ready: number; next: number; back: number; instant: boolean; focus: number };
const LATENCY = 200, SETTLE = 680;
/** 切到別的分頁再回來。無頭瀏覽器沒有分頁可切，改成直接改 visibilityState 再發事件，函式庫聽的就是這個。 */
const leaveAndReturn = (page: Page) => page.evaluate(() => {
  for (const state of ["hidden", "visible"]) {
    Object.defineProperty(document, "visibilityState", { value: state, configurable: true });
    window.dispatchEvent(new Event("visibilitychange"));
  }
});
const rows: Record<string, Row> = {};
const built = await buildApp({ root: "ch26" });
try {
  console.log("寫法｜打開｜三個元件都有資料｜到 12/3｜回 12/2｜回來時馬上有資料｜切回分頁");
  for (const [name, query] of [["各自寫 effect", "how=effect"], ["迷你版，staleTime 0", "how=mini"], ["迷你版，30 秒", "how=mini&stale=30000"], ["TanStack，預設", "how=tan"], ["TanStack，30 秒", "how=tan&stale=30000"]] as const) {
    await stage({ built, open: `/?${query}`, server: { latency: LATENCY } }, async ({ page, server }) => {
      const count = async (act: () => Promise<unknown>) => { const before = server.calls.length; await act(); await page.waitForTimeout(SETTLE); return server.calls.length - before; };
      let ready = 0;
      const open = await count(async () => {
        await page.waitForFunction(() => !/…|讀取中/.test(document.body.innerText));
        ready = Math.max(...await page.evaluate(() => performance.getEntriesByType("resource").filter((r) => r.name.includes("/api/")).map((r) => r.duration))); // 從送出到收完，最慢的那個
      }), next = await count(() => page.getByRole("button", { name: "後一天" }).click());
      if ((await page.locator("#titles").innerText()) !== "週會、客戶簡報") throw new Error("12/3 沒有出現，實驗無效");
      let instant = false;
      const back = await count(async () => { await page.getByRole("button", { name: "前一天" }).click(); await page.waitForTimeout(50); instant = (await page.locator("#titles").innerText()).includes("專案週報"); });
      const focus = await count(() => leaveAndReturn(page));
      rows[name] = { open, ready, next, back, instant, focus };
      console.log([name, `${open} 個`, `約 ${(ready / 1000).toFixed(1)} 秒`, next, back, instant ? "是" : "否", focus].join("｜"));
    });
  }
  console.log("-- key 漏寫日期（staleTime 30 秒），換到 12/3");
  await stage({ built, open: "/?how=wrong&stale=30000" }, async ({ page }) => {
    await page.waitForTimeout(100);
    await page.getByRole("button", { name: "後一天" }).click();
    await page.waitForTimeout(400);
    const title = await page.locator("h1").innerText(), titles = await page.locator("#titles").innerText();
    console.log(`標題 ${title}，內容「${titles}」`);
    check("漏了日期，換天後永遠是舊的", titles.includes("專案週報"));
  });
} finally { built.cleanup(); }
check("各自寫 effect，每次都是三個請求", rows["各自寫 effect"]!.open === 3 && rows["各自寫 effect"]!.back === 3);
check("同一個網址同時要三次，瀏覽器會排隊", rows["各自寫 effect"]!.ready > 2.5 * LATENCY && rows["TanStack，預設"]!.ready < 2 * LATENCY);
check("快取把三個併成一個", Object.entries(rows).every(([k, r]) => k.startsWith("各自") || r.open === 1));
check("有快取，回頭看不必等", Object.entries(rows).every(([k, r]) => r.instant !== k.startsWith("各自")));
check("夠新就連背景重抓都省了", rows["迷你版，30 秒"]!.back === 0 && rows["TanStack，30 秒"]!.back === 0 && rows["TanStack，預設"]!.back === 1);
finish();
