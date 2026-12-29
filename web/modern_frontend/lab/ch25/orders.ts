// 三個請求有 6 種到達順序，全部排一遍。每一格先確認順序真的排出來了，再看畫面。
import type { Browser } from "@playwright/test";
import { start } from "../server/api.ts";
import { buildApp, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";

const DAYS = ["2026-12-02", "2026-12-03", "2026-12-04"] as const;
const ORDERS = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
const short = (d: string) => (d ? `12/${Number(d.slice(8))}` : "空");
type Seen = { date: string; rows: string; loading: boolean; error: string };
type Run = { log: Seen[]; final: string; state: string; served: number };
/** order：三個請求都到了後端才開始放行，照這個順序一個一個放。不靠計時器猜先後。 */
type Plan = { how: string; order?: number[]; wait?: (date: string) => number; clicks?: number; gap?: number; fail?: string; end: number };

/** 開一台自己的後端與一個自己的瀏覽器分頁，互不影響，所以可以同時跑好幾個。 */
async function run(browser: Browser, built: Built, plan: Plan): Promise<Run> {
  const held = new Map<string, () => void>(), wait = plan.wait ?? (() => 0);
  const server = await start({
    publicDir: built.dir, latency: (_, p) => wait(p.slice(-10)),
    handler: async (req, res) => {
      const date = req.url!.slice(-10); // http 模組收到的請求一定有 url
      if (!req.url!.startsWith("/api/")) return false;
      if (plan.order) await new Promise<void>((ok) => held.set(date, ok));
      if (date !== plan.fail) return false;
      await new Promise((r) => setTimeout(r, wait(date)));
      res.writeHead(500).end("{}");
      return true;
    },
  });
  const context = await browser.newContext(), page = await context.newPage();
  const until = async (n: number) => { for (let i = 0; held.size < n; i++) { if (i > 200) throw new Error("請求沒有到齊"); await page.waitForTimeout(20); } };
  try {
    await page.goto(`${server.url}/?how=${plan.how}`);
    const button = page.getByRole("button"), clicks = plan.clicks ?? 2;
    for (let i = 0; i < clicks; i++) {
      if (plan.order) await until(i + 1);
      if (plan.gap) await page.waitForTimeout(plan.gap);
      await button.click();
    }
    if (plan.order) {
      await until(clicks + 1);
      for (const n of plan.order) { held.get(DAYS[n]!)!(); await page.waitForTimeout(80); } // until() 已確認三個都在
    }
    await page.waitForTimeout(plan.end);
    const seen = await page.evaluate(() => ({ log: globalThis.__log, final: document.querySelector("#rows")!.getAttribute("data-date")!, state: document.querySelector("#state")!.textContent! }));
    return { ...seen, served: server.calls.length };
  } finally { await context.close(); await server.close(); }
}

const built = await buildApp({ root: "ch25" });
try {
  await withBrowser(async (browser) => {
    const HOWS = [["naive", "不處理"], ["ignore", "忽略"], ["abort", "取消"], ["latest", "序號"], ["forward", "只往前"]] as const;
    const wrong: Record<string, number> = {}, flash: Record<string, number> = {}, last: string[][] = ORDERS.map(() => []);
    for (const [how] of HOWS) {
      const runs = await Promise.all(ORDERS.map((order) => run(browser, built, { how, order, end: 100 })));
      runs.forEach((r, i) => {
        if (r.served !== 3) throw new Error(`後端只收到 ${r.served} 個請求，實驗無效`);
        last[i]!.push(short(r.final));
        if (r.final !== DAYS[2]) wrong[how] = (wrong[how] ?? 0) + 1;
        // 標題是 12/4，內容卻是別天，而且真的提交過
        if (r.log.some((x) => x.date === DAYS[2] && x.rows && x.rows !== DAYS[2])) flash[how] = (flash[how] ?? 0) + 1;
      });
      if (how === "naive") runs.forEach((r, i) => {
        const arrived = r.log.map((x) => x.rows).filter((x, n, a) => x && x !== a[n - 1]);
        if (arrived.join() !== ORDERS[i]!.map((n) => DAYS[n]).join()) throw new Error(`第 ${i + 1} 種順序沒有排出來：${arrived.map(short).join("→")}`);
      });
    }
    console.log(`-- 標題停在 12/4，最後格子裡是哪一天\n到達順序｜${HOWS.map((h) => h[1]).join("｜")}`);
    ORDERS.forEach((o, i) => console.log(`${o.map((n) => short(DAYS[n]!)).join(" → ")}｜${last[i]!.join("｜")}`));
    console.log(`最後是錯的｜${HOWS.map(([h]) => `${wrong[h] ?? 0}/6`).join("｜")}`);
    console.log(`曾經出現別天的內容｜${HOWS.map(([h]) => `${flash[h] ?? 0}/6`).join("｜")}`);

    console.log("-- 防抖 200 毫秒，12/3 的回應要 700 毫秒，其餘 50 毫秒");
    const slow = (d: string) => (d === DAYS[1] ? 700 : 50);
    const fast = await run(browser, built, { how: "debounce", wait: slow, end: 1100 });
    const calm = await run(browser, built, { how: "debounce", wait: slow, gap: 300, end: 1100 });
    console.log(`連續按：送出 ${fast.served} 個請求，最後是 ${short(fast.final)}\n每 0.3 秒按一次：送出 ${calm.served} 個請求，最後是 ${short(calm.final)}`);

    console.log("-- 12/3 那個請求失敗，而且最後才到");
    const failing = { wait: (d: string) => (d === DAYS[1] ? 400 : 50), fail: DAYS[1], end: 700 };
    const oops = await run(browser, built, { how: "naive", ...failing }), calmly = await run(browser, built, { how: "ignore", ...failing });
    console.log(`不處理：格子 ${short(oops.final)}，「${oops.state}」\n忽略：格子 ${short(calmly.final)}，「${calmly.state}」`);

    console.log("-- 取消，但讀取中用 finally 關掉；每個回應 300 毫秒");
    const fin = await run(browser, built, { how: "finally", wait: () => 300, clicks: 1, gap: 100, end: 600 });
    const steps = fin.log.filter((x) => x.date === DAYS[1]).map((x) => `${x.loading ? "讀取中" : "讀完了"}／${short(x.rows)}`).filter((x, i, a) => x !== a[i - 1]);
    console.log(`標題換成 12/3 之後：${steps.join(" → ")}`);

    console.log("-- 每個回應 800 毫秒，連按 8 次，按完之後多久收到最後一天");
    const when: Record<string, number> = {};
    for (const [how, label] of [["ignore", "忽略"], ["abort", "取消"]] as const) {
      const server = await start({ publicDir: built.dir, latency: 800 });
      const context = await browser.newContext(), page = await context.newPage();
      try {
        await page.goto(`${server.url}/?how=${how}`);
        const button = page.getByRole("button");
        const done = page.waitForResponse((r) => r.url().endsWith("2026-12-10"));
        for (let i = 0; i < 7; i++) await button.click();
        const t = performance.now();
        await button.click();
        await done;
        when[how] = performance.now() - t;
        await page.waitForTimeout(900);
        console.log(`${label}：約 ${(Math.round(when[how] / 100) / 10).toFixed(1)} 秒，後端處理了 ${server.calls.length} 個請求`);
      } finally { await context.close(); await server.close(); }
    }

    check("不處理時，只有最後一個最後到才會對", wrong.naive === 4);
    check("忽略、取消、序號在 6 種順序都對，也沒有閃過別天", ["ignore", "abort", "latest"].every((h) => !wrong[h] && !flash[h]));
    check("只往前走：最後都對，但中間會露出別天", !wrong.forward && (flash.forward ?? 0) > 0);
    check("防抖擋得住連按，擋不住慢慢按", fast.final === DAYS[2] && calm.final !== DAYS[2]);
    check("過期的失敗會蓋掉成功", oops.state.startsWith("失敗") && calmly.state === "讀完了");
    check("finally 會太早說讀完了", fin.log.some((x) => x.date === DAYS[1] && !x.loading && x.rows !== DAYS[1]));
    check("連按 8 次，忽略要排隊，取消不用", when.ignore! > when.abort! * 1.4);
  });
} finally { built.cleanup(); }
finish();
