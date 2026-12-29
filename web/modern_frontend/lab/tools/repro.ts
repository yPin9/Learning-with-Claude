// 重現排程板 v1 的 13 個已知問題。用法：node tools/repro.ts [FE-01 FE-07 …] [--overlay DIR]…
// 印「重現」代表問題還在，「沒有重現」代表修好了（或前提不成立）。加 --expect-fixed 時，只要還有一條重現就回傳 1。
import { stage, type Stage, type StageOptions } from "./stage.ts";
import { buildApp, kb } from "./build.ts";

type Result = { bad: boolean; detail: string };
type Case = { title: string; opts?: Omit<StageOptions, "built" | "overlays">; run: (s: Stage) => Promise<Result> };
const settle = (s: Stage, ms = 250) => s.page.waitForTimeout(ms);
const PROBE = "globalThis.__probe = {}";
const next = (s: Stage) => s.page.getByRole("button", { name: "後一天" }).click();

export const CASES: Record<string, Case> = {
  "FE-01": {
    title: "連按兩次「後一天」，慢的舊回應蓋掉新的",
    opts: { server: { latency: (_, p) => (p.includes("date=2026-12-03") ? 600 : 30) } },
    async run(s) {
      await s.page.locator('[data-id="5"]').first().waitFor();
      await next(s); await next(s);
      await settle(s, 900);
      const shown = await s.page.locator(".block").allInnerTexts();
      return { bad: shown.some((t) => t.includes("週會")), detail: `畫面日期 ${await s.page.locator("#date").getAttribute("data-date")}，格子裡是 ${shown.join("、")}` };
    },
  },
  "FE-02": {
    title: "搜尋結果晚一拍：同一次輸入，Board 多算一次",
    opts: { init: PROBE },
    async run(s) {
      await s.page.locator(".block").first().waitFor();
      await s.page.evaluate(() => { globalThis.__probe!.Board = 0; });
      await s.page.locator("#query").pressSequentially("t");
      await settle(s);
      const n = await s.page.evaluate(() => globalThis.__probe!.Board ?? 0);
      return { bad: n > 1, detail: `輸入 1 個字，Board 執行 ${n} 次` };
    },
  },
  "FE-03": {
    title: "取消第一筆，備註跑到別筆",
    async run(s) {
      await next(s);
      const items = s.page.locator("#mine li");
      await items.nth(1).waitFor();
      await items.nth(0).locator("input").fill("帶投影片");
      await items.nth(0).getByRole("button").click();
      await s.page.waitForFunction(() => document.querySelectorAll("#mine li").length === 1);
      const left = await items.nth(0).innerText(), note = await items.nth(0).locator("input").inputValue();
      return { bad: note !== "", detail: `剩下「${left.split("\n")[0]}」，備註「${note}」` };
    },
  },
  "FE-04": {
    title: "搜尋打一個字，所有格子重算",
    opts: { init: PROBE, server: { seed: "large" } },
    async run(s) {
      await s.page.locator(".block").first().waitFor();
      await s.page.evaluate(() => { globalThis.__probe!.Slot = 0; });
      await s.page.locator("#query").pressSequentially("r"); // 60 間都含 r，畫面不會變
      await settle(s, 400);
      const n = await s.page.evaluate(() => globalThis.__probe!.Slot ?? 0);
      return { bad: n > 0, detail: `畫面沒有變，Slot 執行 ${n} 次` };
    },
  },
  "FE-05": {
    title: "壞資料一路走到畫面深處才爆",
    opts: { server: { seed: "dirty" } },
    async run(s) {
      await next(s); await settle(s, 400);
      const e = s.errors.find((x) => /null|undefined/.test(x));
      return { bad: !!e, detail: e ?? "沒有未處理的例外" };
    },
  },
  "FE-06": {
    title: "一筆壞資料，整頁空白",
    opts: { server: { seed: "dirty" } },
    async run(s) {
      await next(s); await settle(s, 400);
      const text = (await s.page.locator("#root").innerText()).trim();
      return { bad: text === "", detail: text === "" ? "#root 是空的" : "其餘畫面還在" };
    },
  },
  "FE-07": {
    title: "重新整理就回到今天，網址不能分享",
    async run(s) {
      await next(s);
      const url = new URL(s.page.url());
      await s.page.reload();
      const date = await s.page.locator("#date").getAttribute("data-date");
      return { bad: date !== "2026-12-03", detail: `網址 ${url.pathname}${url.search}，重整後 ${date}` };
    },
  },
  "FE-08": {
    title: "連按兩下送出，明明訂到卻說失敗",
    opts: { server: { latency: (m) => (m === "POST" ? 200 : 0) } },
    async run(s) {
      await s.page.locator('[data-room="seoul"] [data-start="16:00"]').click();
      await s.page.locator("#title").fill("面談");
      await s.page.locator("#submit").dblclick();
      await settle(s, 700);
      const posts = s.server.calls.filter((c) => c.method === "POST"), msg = await s.page.locator("#message").innerText();
      return { bad: posts.length > 1, detail: `POST ${posts.length} 次（${posts.map((c) => c.status).join("、")}），畫面說「${msg}」` };
    },
  },
  "FE-09": {
    title: "每換一天就多一條即時連線",
    async run(s) {
      for (let i = 0; i < 4; i++) { await next(s); await settle(s, 80); }
      await settle(s);
      return { bad: s.server.live() > 1, detail: `換 4 天後，伺服器上有 ${s.server.live()} 條連線` };
    },
  },
  "FE-10": {
    title: "沒按報表也要下載報表的程式",
    async run(s) {
      const js = await s.page.evaluate(() => performance.getEntriesByType("resource").filter((r) => r.name.endsWith(".js")).map((r) => new URL(r.name).pathname.slice(1)));
      const first = s.built.assets.filter((a) => js.includes(a.name)), size = first.reduce((n, a) => n + a.gzip, 0);
      if (!first.length) throw new Error("沒有對到任何 JavaScript 檔，量測無效");
      const code = await Promise.all(js.map(async (f) => (await s.page.request.get(`${s.url}/${f}`)).text()));
      return { bad: code.some((c) => c.includes("會議室使用率")), detail: `首頁 JavaScript ${first.length} 個檔，gzip 後 ${kb(size)}` };
    },
  },
  "FE-11": {
    title: "只用鍵盤選不到時段",
    async run(s) {
      await s.page.locator(".slot").first().waitFor();
      const hit: string[] = [];
      for (let i = 0; i < 12; i++) { await s.page.keyboard.press("Tab"); hit.push(await s.page.evaluate(() => document.activeElement?.closest("#board") ? "board" : (document.activeElement?.id || document.activeElement?.tagName || ""))); }
      return { bad: !hit.includes("board"), detail: `按 12 次 Tab，焦點${hit.includes("board") ? "有" : "沒有"}進過排程板` };
    },
  },
  "FE-12": {
    title: "人在洛杉磯，日期少一天",
    opts: { context: { timezoneId: "America/Los_Angeles" } },
    async run(s) {
      const el = s.page.locator("#date"), shown = await el.innerText(), data = await el.getAttribute("data-date");
      return { bad: !shown.includes("2日"), detail: `資料是 ${data}，畫面寫「${shown}」` };
    },
  },
  "FE-13": {
    title: "換日期的空窗裡，標題是新的一天，格子是舊的一天",
    opts: { server: { latency: 500 } },
    async run(s) {
      await s.page.locator('[data-id="5"]').first().waitFor();
      await next(s);
      await settle(s, 150);
      const date = await s.page.locator("#date").innerText(), rows = await s.page.locator(".block").allInnerTexts();
      const busy = await s.page.locator("#board").getAttribute("aria-busy");
      // 清空格子卻不說在讀取也算沒修好：使用者會以為整天都是空的。
      return { bad: rows.length > 0 || busy !== "true", detail: `標題「${date}」，格子「${rows.join("、") || "空的"}」，${busy === "true" ? "有" : "沒有"}標示讀取中` };
    },
  },
};

if (import.meta.main) {
  const args = process.argv.slice(2), overlays: string[] = [], ids: string[] = [];
  let expectFixed = false;
  for (let i = 0; i < args.length; i++) {
    const a = args[i]!;
    if (a === "--overlay") overlays.push(args[++i] ?? "");
    else if (a === "--expect-fixed") expectFixed = true;
    else ids.push(a);
  }
  const unknown = ids.filter((id) => !CASES[id]);
  if (unknown.length) { console.error(`沒有這個編號：${unknown.join("、")}`); process.exit(2); }
  const run = ids.length ? ids : Object.keys(CASES);
  const built = await buildApp({ overlays });
  let bad = 0;
  try {
    for (const id of run) {
      const c = CASES[id]!, r = await stage({ ...c.opts, built }, c.run);
      if (r.bad) bad++;
      console.log(`${id} ${r.bad ? "重現" : "沒有重現"}  ${c.title}\n      ${r.detail}`);
    }
  } finally { built.cleanup(); }
  console.log(`${bad}/${run.length} 條重現`);
  if (expectFixed && bad) process.exitCode = 1;
}
