// 換日期的動畫：什麼時候動、動的是哪一天、動畫中點不點得到、減少動態時有沒有真的停。
import type { Page } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

/** 每一格看一次：換頁動畫剛開始時，標題與格子各是什麼。 */
const WATCH = `
  globalThis.seen = [];
  let on = false;
  const look = () => {
    const names = document.getAnimations().filter((a) => a.effect?.pseudoElement?.startsWith("::view-transition")).map((a) => a.animationName).filter(Boolean);
    if (names.length && !on) globalThis.seen.push({ names: [...new Set(names)].sort().join("、"), date: document.querySelector("#date")?.textContent, blocks: [...document.querySelectorAll(".block")].map((b) => b.textContent).join("、") });
    on = names.length > 0;
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
`;
type Seen = { names: string; date: string; blocks: string };
const seen = (page: Page) => page.evaluate(() => (globalThis as unknown as { seen: Seen[] }).seen);
const next = (page: Page) => page.getByRole("button", { name: "後一天" }).click();
const SLOW = "::view-transition-old(*), ::view-transition-new(*) { animation-duration: 1200ms !important; }";

const slide = await buildApp({ overlays: ["ch23/slide"] }), app = await buildApp({ overlays: ["ch17/app", "ch23/app"] }), leaky = await buildApp({ overlays: ["ch23/app"] });
const first: Seen[] = [];
let reduced = -1;
const late: boolean[] = [], others: string[] = [], clicks: string[] = [];
try {
  for (const [label, built] of [["跟著按鈕動", slide], ["跟著資料動", app]] as const) {
    await stage({ built, init: WATCH, server: { latency: 300 } }, async ({ page, server }) => {
      await page.locator('.block[data-id="5"]').waitFor();
      await page.waitForTimeout(100);
      const before = (await seen(page)).length;
      await next(page);
      await page.locator('.block[data-id="2"]').waitFor();
      await page.waitForTimeout(400);
      const s = (await seen(page)).slice(before);
      if (!s[0]) throw new Error("沒有錄到動畫");
      first.push(s[0]);
      console.log(`${label}：動畫 ${s.length} 次（${s[0].names}）\n  動畫開始時，標題「${s[0].date}」，格子「${s[0].blocks}」`);
    });
  }
  for (const [label, built] of [["跟著按鈕動", slide], ["跟著資料動", app]] as const) await stage({ built }, async ({ page, server }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await page.waitForTimeout(300);
    await page.addStyleTag({ content: SLOW });
    const n = server.calls.length, t = performance.now();
    await next(page);
    while (server.calls.length === n && performance.now() - t < 5000) await page.waitForTimeout(10);
    late.push(performance.now() - t > 1000);
    console.log(`${label}，把動畫放慢到 1.2 秒：新一天的請求${late.at(-1) ? "等動畫播完才送出" : "立刻送出"}`);
  });
  for (const [label, built] of [["疊上 ch17/app", app], ["v1 的訂閱沒有清理", leaky]] as const) await stage({ built, init: WATCH }, async ({ page, server }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await next(page);
    await page.locator('.block[data-id="2"]').waitFor();
    await page.waitForTimeout(400);
    const n = (await seen(page)).length;
    await page.request.post(`${server.url}/api/bookings`, { headers: { "x-user": "azhe" }, data: { room: "seoul", title: "面試", date: "2026-12-03", start: "15:00", end: "16:00" } });
    await page.waitForTimeout(400);
    const more = (await seen(page)).slice(n);
    if (!(await page.locator(".block").allInnerTexts()).join().includes("面試") && built === app) throw new Error("畫面沒有更新，量測無效");
    others.push(more.length ? "板子自己滑了起來" : "板子沒有滑動");
    console.log(`別人訂了一筆，${label}：${others.at(-1)}`);
  });
  await stage({ built: app, init: WATCH, context: { reducedMotion: "reduce" } }, async ({ page }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await next(page);
    await page.locator('.block[data-id="2"]').waitFor();
    await page.waitForTimeout(300);
    reduced = (await seen(page)).length;
    console.log(`系統設定「減少動態」：換日期後，動畫 ${reduced} 次，格子「${(await page.locator(".block").allInnerTexts()).join("、")}」`);
  });
  for (const [label, css] of [["瀏覽器預設", ":root { view-transition-name: root; } ::view-transition { pointer-events: auto; }"], ["motion.css 的兩行", ""]] as const) {
    await stage({ built: app, init: WATCH }, async ({ page }) => {
      await page.locator('.block[data-id="5"]').waitFor();
      await page.waitForTimeout(100);
      await page.addStyleTag({ content: SLOW + css });
      const box = (await page.getByRole("button", { name: "後一天" }).boundingBox())!; // 上面已等到畫面
      const n = (await seen(page)).length;
      const hit = () => page.mouse.click(box.x + 5, box.y + 5); // 直接點座標，不讓 Playwright 幫忙等
      await hit();
      await page.waitForFunction((n) => (globalThis as unknown as { seen: unknown[] }).seen.length > n, n);
      await page.waitForTimeout(100);
      await hit();
      await page.waitForTimeout(100);
      clicks.push(await page.locator("#date").innerText());
      console.log(`動畫中再按一次「後一天」，${label}：停在 ${clicks.at(-1)}`);
    });
  }
} finally { slide.cleanup(); app.cleanup(); leaky.cleanup(); }
check("跟著按鈕動，滑進來的是前一天的預約；跟著資料動才對", first[0]!.blocks.includes("專案週報") && first[1]!.blocks.includes("週會"));
check("跟著按鈕動，連抓資料的 effect 都被動畫延後", late[0] === true && late[1] === false);
check("別人的變動不觸發換頁動畫；沒清理的舊訂閱會", others[0] === "板子沒有滑動" && others[1] === "板子自己滑了起來");
check("減少動態時一次動畫都沒有", reduced === 0);
check("動畫中的點擊：預設被吃掉，設定後有反應", clicks[0] === "12月3日週四" && clicks[1] === "12月4日週五");
finish();
