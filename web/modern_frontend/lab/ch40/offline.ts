// 排程板的離線行為，從第一次造訪到斷線取消再恢復。後端真的關掉，不只是模擬斷線。
import type { Page } from "@playwright/test";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { pwa } from "./pwa.ts";

export const STACK = ["ch15", "ch16", "ch17", "ch18", "ch21", "ch22", "ch25"].map((c) => `${c}/app`);
const at = (page: Page, time: string) => page.clock.setFixedTime(`2026-12-02T${time}:00+08:00`);
const text = async (page: Page, id: string) => (await page.locator(id).innerText()).trim();
const blocks = (page: Page) => page.locator(".block").count();

if (import.meta.main) {
  const before = await buildApp({ overlays: STACK }), after = await buildApp({ overlays: [...STACK, "ch40/app"], plugins: [pwa()] });
  try {
    await withBrowser(async (browser) => {
      const visit = async (built: typeof before, latency?: () => number) => {
        const server = await start({ publicDir: built.dir, ...(latency && { latency }) });
        const context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei" });
        context.setDefaultTimeout(8000);
        const page = await context.newPage();
        await at(page, "14:02");
        await page.goto(server.url);
        await page.locator(".block").first().waitFor();
        return { server, context, page };
      };
      const down = (s: Awaited<ReturnType<typeof visit>>) => s.server.close();

      console.log("-- 沒有 service worker：看過一次，後端關掉，重新整理");
      const a = await visit(before);
      await down(a);
      const failed = await a.page.reload().then(() => "", (e: Error) => /ERR_\w+/.exec(e.message)?.[0] ?? e.message);
      check("整頁打不開", failed === "ERR_CONNECTION_REFUSED", failed);
      await a.context.close();

      console.log("-- 有 service worker：同樣只來過一次");
      const b = await visit(after), port = Number(new URL(b.server.url).port);
      await b.page.evaluate(() => navigator.serviceWorker.ready);
      await down(b);
      await at(b.page, "15:30");
      await b.page.reload();
      await b.page.locator("#source", { hasText: "連不上" }).waitFor();
      check("看得到今天的板子", (await blocks(b.page)) > 0 && (await b.page.locator(".row").count()) === 4, `${await blocks(b.page)} 筆預約，${(await b.page.locator(".row").count()) - 1} 間會議室`);
      check("寫出資料是幾點的", (await text(b.page, "#source")).includes("14:02"), await text(b.page, "#source"));
      check("navigator.onLine 仍然說有網路", await b.page.evaluate(() => navigator.onLine), "true");
      await b.page.getByRole("button", { name: "後一天" }).click();
      await b.page.locator("#source", { hasText: "沒有存過" }).waitFor();
      check("沒看過的日期不假裝是空的", true, await text(b.page, "#source"));

      console.log("-- 斷線時取消與訂房");
      await b.page.getByRole("button", { name: "前一天" }).click();
      const mine = b.page.locator("#mine li").first(), id = await mine.getAttribute("data-id");
      await mine.getByRole("button", { name: "取消" }).click();
      await mine.locator(".waiting").waitFor();
      check("取消先記下", await b.page.locator(`.block[data-id="${id}"]`).count() === 1, await mine.locator(".waiting").innerText());
      await b.page.locator('[data-room="seoul"] [data-start="16:00"]').click();
      await b.page.locator("#title").fill("面談");
      await b.page.locator("#submit").click();
      await b.page.locator("#message", { hasText: "連不上" }).waitFor();
      check("訂房不排隊", true, await text(b.page, "#message"));

      console.log("-- 後端恢復，按「再試一次」");
      const back = await start({ publicDir: after.dir, port });
      await b.page.locator("#retry").click();
      await b.page.waitForFunction((x) => !document.querySelector(`#mine li[data-id="${x}"]`), id);
      const wrote = back.calls.filter((c) => c.method !== "GET").map((c) => `${c.method} ${c.path} ${c.status}`);
      check("取消補送出去，訂房沒有", wrote.length === 1 && wrote[0]!.startsWith("DELETE"), wrote.join("、"));
      check("提示消失", (await text(b.page, "#source")) === "");
      await back.close();
      await b.context.close();

      console.log("-- 後端沒有關，只是很慢（每個請求 4 秒）");
      let slow = 0;
      const c = await visit(after, () => slow);
      await c.page.evaluate(() => navigator.serviceWorker.ready);
      slow = 4000;
      const t = performance.now();
      await c.page.reload();
      await c.page.locator(".block").first().waitFor();
      const first = performance.now() - t;
      check("一秒多就看到存的那份", first > 900 && first < 3000, `${(await text(c.page, "#source"))}`);
      await c.page.waitForFunction(() => document.querySelector("#source")?.textContent === "");
      check("新的到了就換掉", performance.now() - t > 3900);
      await c.server.close();
    });
  } finally { before.cleanup(); after.cleanup(); }
  finish();
}
