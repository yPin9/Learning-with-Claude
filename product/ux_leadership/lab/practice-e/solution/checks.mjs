// 九類檢查。每一類回傳 { seen, findings, unstable }：
//   seen      實際看了幾個東西。0 代表什麼都沒看，gate.mjs 會當成失敗
//   findings  { rule, at, note }；rule＋at 是豁免與基準線認人的依據，所以 at 不放行號與量到的數字
//   unstable  重跑之後才過的項目，不擋，但要印出來
// 檢查本身都來自前面各章，這裡只負責叫它們、收結果、確認它們真的有看。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFile } from "node:child_process";
import { createRequire } from "node:module";
import { start } from "../../app/server.mjs";
import { strings, check as badWords } from "../../ch13/lint_words.mjs";
import { lintHtml, lintPage } from "../../ch20/lint.mjs";
import { measure, over, VISITS } from "../../ch30/measure.mjs";
import { STATES, TAGS, visit, suspects, orphanErrors } from "../../ch32/lib.mjs";
import { walk as keyboard } from "../../ch32/walk.mjs";
import { runLive } from "../../practice-b/check.mjs";

const LAB = path.join(import.meta.dirname, "../..");
const AXE = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const MUST = ["index.html", "book.html", "mine.html", "rooms.html", "upgrade.html"];
// INP 沿用 ch30 的 200：改好的約一兩個畫面更新，壞的是 300 ms，中間很寬。
// CLS 比 web.dev 的 0.1 嚴：改好的是 0，弄壞時最低量到 0.06（電腦忙的時候），0.1 會漏掉它
export const BUDGET = { cls: 0.05, inp: 200 };
const F = (rule, at, note) => ({ rule, at, note });
const why = (e) => String(e?.message ?? e).split("\n")[0].slice(0, 90);
const broken = (at, e) => F("gate/broken", at, `量不到：${why(e)}`);

const htmlFiles = (dir) => fs.readdirSync(dir, { recursive: true }).filter((f) => f.endsWith(".html")).sort();
const sources = (dir) => fs.readdirSync(dir).filter((f) => /\.(html|js)$/.test(f)).sort();

// 不能匯入的腳本用子程序跑。結束碼 1 是「有問題」，不是「壞了」，所以要靠一定會印的那一行確認它真的跑完
async function tool(script, args, mustSay) {
  const out = await new Promise((ok) => execFile("node", [script, ...args], { cwd: LAB, timeout: 60_000 }, (e, so, se) => ok({ so, se })));
  if (!mustSay.test(out.so)) throw new Error(`${script} 沒有跑完：${out.se.trim().split("\n").find((l) => /Error:|exceeded/.test(l)) ?? "沒有輸出"}`);
  return out.so.split("\n");
}
async function open({ dir, browser }, use) { // 每次用自己的伺服器與分頁，壞掉一個不影響別人
  const srv = await start({ publicDir: dir, latency: 0 }), page = await browser.newPage();
  try { return await use(page, srv.url); } finally { await page.close(); await srv.close(); }
}

// 檢查丟例外（多半是等太久）時，等別的檢查做完再試一次；兩次都不行才算量不到
// 頁面本身就壞了的話，原因已經知道，不必再懷疑電腦忙
const retry = (ctx, fn) => fn().catch(async (e) => { if (ctx.dead.length) throw e; await ctx.quiet; return fn(); });

// 1. 每一頁打得開。後面的檢查都假設頁面是活的，先確認這件事
export async function page(ctx) {
  const files = [...new Set([...MUST, ...htmlFiles(ctx.dir)])];
  const got = await Promise.all(files.map((f) => retry(ctx, () => open(ctx, async (p, url) => {
    const bad = [];
    p.on("pageerror", (e) => bad.push(F("page/script", f, `程式出錯：${why(e)}`)));
    p.on("response", (r) => { const u = new URL(r.url()); if (r.status() >= 400 && !/^\/(api\/|favicon)/.test(u.pathname)) bad.push(F("page/missing", f, `${u.pathname} 回傳 ${r.status()}`)); });
    await p.goto(`${url}/${f}`, { waitUntil: "networkidle" });
    if (!(await p.locator("main h1").count())) bad.push(F("page/empty", f, "沒有主要內容"));
    return bad;
  })).catch((e) => [broken(f, e)])));
  return { seen: files.length, findings: got.flat() };
}

// 2＋3. 同一趟走完八個狀態：axe 看宣告，control 看 axe 看不到的
async function states(ctx) {
  for (const f of htmlFiles(ctx.dir)) if (!MUST.includes(f)) STATES[f] ??= [`/${f}`]; // 新加的頁面自動納入
  const one = (s) => open(ctx, async (p, url) => {
    const axe = [], control = [];
    await visit(p, url, s);
    const c = await suspects(p), key = s.includes("：") ? s.split("：")[0] : s;
    if (key === s) {
      if (c.fake) control.push(...Array(c.fake).fill(F("control/fake", s, "樣子像按鈕或選單，鍵盤停不到")));
      if (c.nolabel) control.push(...Array(c.nolabel).fill(F("control/nolabel", s, "欄位沒有 <label>")));
      await p.setViewportSize({ width: 320, height: 640 });
      const w = await p.evaluate(() => { // 資料表格可以左右捲（WCAG 1.4.10 的例外），所以量的時候先收起來
        const t = [...document.querySelectorAll("table")]; for (const e of t) e.style.display = "none";
        const n = document.documentElement.scrollWidth; for (const e of t) e.style.display = "";
        return n;
      });
      if (w > 320) control.push(F("control/reflow", s, "放大到 400% 時要左右捲"));
      await p.setViewportSize({ width: 1280, height: 720 });
    }
    for (const id of await orphanErrors(p)) control.push(F("control/orphan-error", `${s} #${id}`, "標成有錯，但說明沒有接到欄位"));
    if (s === "會議室：找不到") { // 卡片都不見了，要有一句話，而且不能說找到了
      const said = () => p.evaluate(() => [...document.querySelectorAll("[role=status]")].map((e) => e.textContent.trim()).join(""));
      for (let t = 0; t < 2000 && !/沒有/.test(await said()); t += 100) await p.waitForTimeout(100);
      const text = await said(), cards = await p.locator("#list .card:visible").count();
      if (cards || !/沒有/.test(text)) control.push(F("control/silent", s, text ? `畫面上 ${cards} 間，卻說「${text}」` : "找不到時沒有任何說明"));
    }
    await p.addScriptTag({ path: AXE });
    const r = await p.evaluate(async (tags) => {
      const { violations, incomplete, passes } = await window.axe.run(document, { runOnly: tags, rules: { "target-size": { enabled: true } } });
      const flat = (xs) => xs.flatMap((v) => v.nodes.map((n) => [v.id, n.target.join(" ")]));
      return { bad: flat(violations), unsure: flat(incomplete), passes: passes.length };
    }, TAGS);
    if (!r.passes) throw new Error("axe 沒有檢查到任何東西");
    axe.push(...r.bad.map(([id, at]) => F(`axe/${id}`, `${s} ${at}`, "違反規則")), ...r.unsure.map(([id, at]) => F(`axe/unsure-${id}`, `${s} ${at}`, "axe 無法判定，要人看過並登記")));
    return { axe, control };
  });
  const got = await Promise.all(Object.keys(STATES).map((s) => retry(ctx, () => one(s)).catch((e) => ({ dead: true, axe: [broken(s, e)], control: [broken(s, e)] }))));
  const seen = got.filter((r) => !r.dead).length;
  return { axe: { seen, findings: got.flatMap((r) => r.axe) }, control: { seen, findings: got.flatMap((r) => r.control) } };
}

// 4. 從首頁開始，只用鍵盤訂一間、取消、復原
export async function walk(ctx) {
  const once = () => open(ctx, (p, url) => keyboard(p, url));
  let r = await once(), unstable = [];
  if (!r.ok && !ctx.dead.length) { await ctx.quiet; const again = await once(); if (again.ok) unstable = [`鍵盤走完：第一次${r.why || r.bad[0]}`]; r = again; }
  const findings = [...(r.why ? [F("walk/stuck", "從首頁訂到取消", r.why)] : []), ...r.bad.map((b) => F("walk/focus", ...b.split("：").reverse()))];
  if (!r.ok && !findings.length) findings.push(F("walk/stuck", "從首頁訂到取消", "沒走完，也沒有說原因"));
  return { seen: r.log.length + (r.ok ? 0 : 1), findings, unstable };
}

// 5. 訂房行為：ch12 的 11 項用子程序跑（它一匯入就會執行），練習 B 的 16 項直接匯入
export async function flow(ctx) {
  const twelve = async () => {
    const rows = (await tool("ch12/verify.mjs", ["--public", ctx.dir], /\d+ 項，沒過 \d+ 項/)).map((l) => l.match(/^ {2}(過 {2}|沒過) (.+?)｜(.*)$/)).filter(Boolean);
    return rows.map(([, ok, name, note]) => [name, ok !== "沒過", note]);
  };
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "gate-")); // runLive 要的是「裡面有 public/ 的目錄」
  fs.symlinkSync(ctx.dir, path.join(root, "public"));
  const live = async (only) => (await runLive(ctx.browser, root, { only, jobs: only ? 3 : 5 })).rows;
  const unstable = [];
  // 沒過的項目等別的檢查做完再跑。電腦一忙，好幾項會一起逾時，所以不能用「壞得多就是真的壞」來省這一步
  const settle = async (run, times) => {
    let rows = await run();
    for (let i = 0; i < times && rows.some(([, ok]) => !ok); i++) {
      await ctx.quiet;
      const bad = rows.filter(([, ok]) => !ok).map(([n]) => n), next = await run(bad);
      const saved = next.filter(([n, ok]) => ok && bad.includes(n)).map(([n]) => n);
      unstable.push(...saved.map((n) => `${n}：沒過，重跑才過`));
      rows = rows.map((r) => (bad.includes(r[0]) ? next.find(([n]) => n === r[0]) ?? r : r));
      if (!saved.length) break; // 一項都沒救回來，再跑也一樣
    }
    return rows;
  };
  try {
    const crash = [], safe = (at, p) => p.catch((e) => { crash.push(broken(at, e)); return []; }); // 一支當掉，另一支的結果還是要留下來
    const rows = (await Promise.all([safe("ch12 的 11 項", retry(ctx, () => settle(twelve, 1))), safe("練習 B 的 16 項", settle(live, 2))])).flat();
    return { seen: rows.length, findings: [...crash, ...rows.filter(([, ok]) => !ok).map(([n, , note]) => F("flow/behaviour", n, note))], unstable };
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
}

// 6. 會議室頁的位移與卡頓。兩種雜訊的方向相反，所以再量一次的規則也相反：
//    INP 電腦忙只會變大 → 超標就等別的檢查做完再量，三次都超標才算
//    CLS 電腦忙反而會變小（圖片分批到，位移被拆散）→ 量到一次超標就算，不給重來
export async function vitals(ctx) {
  const visits = [VISITS[0], VISITS[1], VISITS[3]], findings = [], unstable = [];
  await Promise.all(visits.map(async (v) => {
    const take = () => retry(ctx, async () => over(await measure(ctx.browser, ctx.dir, v), BUDGET)), first = await take();
    if (first.includes("cls")) findings.push(F("vitals/cls", v.name, `超過 ${BUDGET.cls}`));
    let slow = first.includes("inp");
    for (let i = 0; i < 2 && slow; i++) { await ctx.quiet; slow = (await take()).includes("inp"); }
    if (slow) findings.push(F("vitals/inp", v.name, `三次都超過 ${BUDGET.inp} ms`));
    else if (first.includes("inp")) unstable.push(`${v.name}的 INP：量過超標，再量就沒有`);
  }));
  return { seen: visits.length, findings, unstable };
}

// 7. 用詞，以及後端每一種錯誤都有專屬句子
export async function words(ctx) {
  const all = sources(ctx.dir).flatMap((f) => strings(path.join(ctx.dir, f)).map(([, s]) => [f, s]));
  const findings = all.flatMap(([f, s]) => badWords(s).map(([w, use]) => F("words/term", `${f} 「${w}」`, `「${s.slice(0, 24)}」→ ${use}`)));
  // coverage.mjs 在「全部都缺」時只印總數、不列明細，所以缺幾種要從第一行算，不能數明細有幾行
  const lines = await tool("ch13/coverage.mjs", [ctx.dir], /後端 \d+ 種錯誤，有專屬句子 \d+ 種/), [total, said] = lines[0].match(/後端 (\d+) .*句子 (\d+) /).slice(1).map(Number);
  const list = lines.slice(1).map((l) => l.trim().replace(/^缺 /, "").replace("　", "，")).filter(Boolean).join("；") || "一句都沒有";
  findings.push(...Array(total - said).fill(F("words/no-message", "messages.js", list)));
  return { seen: all.length, findings };
}

// 8. 黑暗模式。用伺服器開頁面，不用 ch20 命令列的 file://，否則 /style.css 與 JS 都載不到
const SELLS = /加購|訂閱|每月自動扣款/, EXIT = /取消(加購|訂閱|方案|續約)|退訂/;
export async function dark(ctx) {
  const files = htmlFiles(ctx.dir);
  const got = await Promise.all(files.map((f) => retry(ctx, () => open(ctx, async (p, url) => {
    await p.goto(`${url}/${f}`, { waitUntil: "networkidle" });
    const all = [...await lintPage(p), ...lintHtml(fs.readFileSync(path.join(ctx.dir, f), "utf8"))]; // 畫面與原始碼各看一次，重複的只算一個
    const hits = [...new Map(all.map((x) => [`${x.rule} ${x.text}`, x])).values()];
    return { f, hits, sells: SELLS.test(await p.locator("main").innerText()), exits: (await p.locator("main a, main button").allInnerTexts()).filter((t) => EXIT.test(t)) };
  })).catch((e) => ({ f, dead: broken(f, e), hits: [], exits: [] }))));
  const findings = got.flatMap(({ f, dead, hits }) => [...(dead ? [dead] : []), ...hits.filter((x) => x.level === "error").map((x) => F(`dark/${x.rule}`, f, x.text))]);
  // ch20 進階提過的對稱性，最小版：賣會持續扣款的東西，全站至少要有一個取消的入口
  if (!got.some((r) => r.exits.length)) findings.push(...got.filter((r) => r.sells).map((r) => F("dark/no-exit", r.f, "賣會持續扣款的東西，全站卻沒有取消的入口")));
  return { seen: files.length, findings, unstable: got.flatMap(({ f, hits }) => hits.filter((x) => x.level !== "error").map((x) => `${f} ${x.rule}：${x.text}`)) };
}

// 9. 畫面上的數字對後端規則
export async function facts(ctx) {
  const lines = await tool("ch37/facts.mjs", ["--public", ctx.dir], /核對 \d+ 處宣稱/);
  const findings = lines.map((l) => l.match(/^ {2}不符 ([^:]+):\d+｜(.*)$/)).filter(Boolean).map(([, f, s]) => F("facts/mismatch", `${f} ${s.match(/「.*?」/)[0]}`, s));
  const n = Number(lines.join("\n").match(/核對 (\d+) 處/)[1]);
  return { seen: sources(ctx.dir).length, findings, unstable: n ? [] : ["畫面上沒有認得出來的數字可以核對"] };
}

export const NAMES = { // 代號：[名稱, 沒過時誰會怎樣]
  page: ["每一頁打得開", "有人會看到壞掉的頁面"],
  axe: ["無障礙規則", "有人看不清楚，或報讀軟體唸不出來"],
  control: ["欄位與控制項", "有人聽不到欄位名稱、按不到按鈕，或放大後要左右捲"],
  walk: ["只用鍵盤走完", "不用滑鼠的人訂不到會議室"],
  flow: ["訂房行為", "填錯、時段被占或斷線時，要重填或訂錯"],
  vitals: ["位移與卡頓", "畫面跳動讓人按錯，或打字沒反應"],
  words: ["用詞與錯誤訊息", "看不懂畫面在說什麼，出錯後不知道下一步"],
  dark: ["黑暗模式", "被收了沒有同意的錢，或想退退不掉"],
  facts: ["畫面上的事實", "照著畫面做，卻被系統拒絕"],
};
const QUICK = { words, facts }; // 不開瀏覽器的

export async function runChecks(dir, browser, only) {
  const picked = Object.keys(NAMES).filter((k) => !only || only.includes(k)), out = {};
  const short = { newPage: async (o) => { const p = await browser.newPage(o); p.setDefaultTimeout(8000); return p; }, newContext: (o) => browser.newContext(o) }; // 等不到元素時 8 秒就放棄，預設是 30 秒
  let release, quiet = Promise.resolve(); // 第一輪都結束，才輪到重跑的人
  const ctx = { dir: path.resolve(dir), browser: short, dead: [] };
  // 練習 B 的 submit() 在按不到按鈕時，會留下一個沒人接的逾時。該項檢查已經記成沒過，這裡只留紀錄，不讓整個關卡中斷
  const stray = [], catchStray = (e) => stray.push(`有背景等待沒有人接：${why(e)}`);
  process.on("unhandledRejection", catchStray);
  let pending = 0;
  const done = () => { if (--pending === 0) release?.(); };
  const job = async (names, fn) => {
    if (!names.some((n) => picked.includes(n))) return;
    pending++;
    let counted = false; const once = () => { if (!counted) { counted = true; done(); } };
    const mine = { ...ctx, get quiet() { once(); return quiet; } }; // 開始等，就代表自己的第一輪做完了
    const limit = new Promise((_, no) => { setTimeout(() => no(new Error("超過 120 秒")), 120_000).unref(); });
    return Promise.race([(async () => fn(mine))(), limit]).then((r) => { for (const n of names) out[n] = names.length > 1 ? r[n] : r; }, (e) => { for (const n of names) out[n] = { seen: 0, findings: [broken(NAMES[n][0], e)] }; }).finally(once);
  };
  await job(["page"], page); // 先花一兩秒確認頁面是活的
  quiet = new Promise((r) => { release = r; });
  ctx.dead = (out.page?.findings ?? []).map((f) => f.at);
  const onPath = (fn) => (c) => { const d = c.dead.filter((f) => /^(index|book|mine)/.test(f)); if (d.length) throw new Error(`${[...new Set(d)].join("、")} 是壞的，沒有往下走`); return fn(c); };
  await Promise.all([job(["axe", "control"], states), job(["walk"], onPath(walk)), job(["flow"], onPath(flow)), job(["vitals"], vitals), job(["words"], words), job(["dark"], dark), job(["facts"], facts)]);
  process.off("unhandledRejection", catchStray);
  if (stray.length && out.flow) out.flow.unstable = [...(out.flow.unstable ?? []), ...new Set(stray)];
  return Object.fromEntries(picked.map((k) => [k, { unstable: [], ...out[k] }]));
}
export const needsBrowser = (only) => !only || only.some((k) => !(k in QUICK));
