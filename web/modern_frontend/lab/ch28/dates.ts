// 換日期的空窗：五種寫法，各看四件事。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const sec = (ms: number) => (ms < 150 ? "不到 0.15 秒" : `約 ${(ms / 1000).toFixed(1)} 秒`);
type Row = { mid: string; three: string; fast: number; back: string };
const got: Record<string, Row> = {};
const built = await buildApp({ root: "ch28" });
try {
  console.log("寫法｜按下 0.15 秒後（回應要 0.5 秒）｜很快按三次，停在｜回應 30 毫秒時，多久看到｜回到看過的一天");
  for (const [how, name] of [["flag", "loading 旗標"], ["suspense", "Suspense＋key"], ["transition", "Transition"], ["updater", "Transition＋函式更新"], ["deferred", "useDeferredValue"]] as const) {
    const row = {} as Row; // 下面四個欄位都會填
    let wait = 500; // 後端每次都來問這個值，中途可以改
    await stage({ built, open: `/dates?how=${how}`, server: { latency: () => wait } }, async ({ page, url }) => {
      const again = () => page.goto(`${url}/dates?how=${how}`); // 重新載入，快取歸零
      const next = page.getByRole("button", { name: "後一天" }), grid = page.locator("#grid");
      await page.getByText("專案週報").waitFor();
      await next.click(); await page.waitForTimeout(150);
      const g = page.locator("#grid").filter({ visible: true });
      row.mid = `標題 ${(await page.locator("h1").innerText()).slice(8)} 日，格子「${await g.innerText()}」${(await g.getAttribute("aria-busy")) === "true" ? "，有標示" : ""}`;
      await page.getByText("客戶簡報").waitFor();
      await page.evaluate(() => { globalThis.__log.length = 0; });
      await page.getByRole("button", { name: "前一天" }).click(); await page.waitForTimeout(50);
      row.back = (await page.evaluate(() => globalThis.__log)).includes("讀取中") ? "閃過讀取中" : "直接出現";
      await grid.first().waitFor();

      await again();
      await page.getByText("專案週報").waitFor();
      await page.evaluate(() => { const b = document.querySelector("button")!; for (let i = 0; i < 3; i++) setTimeout(() => b.click(), i * 40); });
      await page.waitForTimeout(1200);
      row.three = `${(await page.locator("h1").innerText()).slice(8)} 日`;

      wait = 30;
      await again();
      await page.getByText("專案週報").waitFor();
      await page.waitForTimeout(500);
      row.fast = await page.evaluate(() => new Promise<number>((ok) => {
        const t = performance.now();
        new MutationObserver((_, o) => { const g = [...document.querySelectorAll("#grid")].find((x) => (x as HTMLElement).offsetParent !== null); if (g?.textContent?.includes("客戶簡報")) { o.disconnect(); ok(performance.now() - t); } }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true });
        document.querySelector("button")!.click();
      }));
    });
    got[how] = row;
    console.log([name, row.mid, row.three, sec(row.fast), row.back].join("｜"));
  }
} finally { built.cleanup(); }
console.log("-- 排程板，疊上 ch28/app");
const board = await buildApp({ overlays: ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app", "ch25/app", "ch26/app", "ch28/app"] });
const fast: Record<number, number> = {};
try {
  await stage({ built: board, server: { latency: 500 } }, async ({ page }) => {
    const next = page.getByRole("button", { name: "後一天" }), blocks = page.locator(".block");
    const high = () => page.locator("#board").evaluate((e) => Math.round(e.getBoundingClientRect().height));
    await blocks.first().waitFor();
    const before = await high();
    await next.click(); await page.waitForTimeout(150);
    const during = await high(), slots = await page.locator(".slot").count();
    console.log(`按下 0.15 秒後：標題「${await page.locator("#date").innerText()}」，可以按的格子 ${slots} 個，畫面說「${await page.locator("#board-state").innerText()}」`);
    await blocks.first().waitFor();
    console.log(`板子高度：之前 ${before}、讀取中 ${during}、之後 ${await high()}`);
    check("讀取中沒有可以按的格子，高度也不變", slots === 0 && before === during && during === (await high()));
    await page.getByRole("button", { name: "前一天" }).click();
    const now = await blocks.allInnerTexts();
    console.log(`回到看過的一天：${now.join("、")}`);
    check("看過的直接出現", now.some((t) => t.includes("專案週報")));
    await page.route("**/api/bookings?date=2026-12-04", (r) => r.fulfill({ status: 403, json: { code: "E-4030" } }));
    await next.click(); await next.click();
    await page.getByRole("button", { name: "再試一次" }).waitFor();
    console.log(`讀不到時：可以按的格子 ${await page.locator(".slot").count()} 個，畫面說「${(await page.locator("#board-state").innerText()).replace("再試一次", "")}」`);
    await page.unroute("**/api/bookings?date=2026-12-04");
    await page.getByRole("button", { name: "再試一次" }).click();
    await page.getByText("設計評審").first().waitFor();
    console.log("按「再試一次」：出現設計評審");
  });
  await stage({ built: board, server: { latency: 30 } }, async ({ page }) => {
    await page.locator(".block").first().waitFor();
    await page.waitForTimeout(500);
    fast[0] = await page.evaluate(() => new Promise<number>((ok) => {
      const t = performance.now();
      new MutationObserver((_, o) => { if (document.querySelector('.block[data-id="1"]')) { o.disconnect(); ok(performance.now() - t); } }).observe(document.body, { subtree: true, childList: true });
      [...document.querySelectorAll("button")].find((b) => b.textContent === "後一天")!.click(); // 標題列一定有這個按鈕
    }));
    console.log(`回應 30 毫秒時：${sec(fast[0])}看到`);
  });
} finally { board.cleanup(); }
check("Suspense 的 fallback 出現後，至少留約 0.3 秒", got.suspense!.fast > 250 && got.flag!.fast < 150 && fast[0]! < 150);
check("Transition 期間，標題和格子都是舊的", got.transition!.mid.startsWith("標題 02") && got.transition!.mid.includes("專案週報"));
check("直接用畫面上的日期加一天，Transition 會吃掉點擊", got.transition!.three === "03 日" && got.updater!.three === "05 日");
check("useDeferredValue 讓標題和格子對不上", got.deferred!.mid.startsWith("標題 03") && got.deferred!.mid.includes("專案週報"));
finish();
