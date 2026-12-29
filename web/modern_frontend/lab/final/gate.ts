// 上線關卡。用法：node final/gate.ts final/my-board [--only 大小] [--hurry] [--reveal]
// 十一關都要跑到而且都過，結束代碼才是 0。沒跑到、沒量到、只跑一部分，都算失敗。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { Browser } from "@playwright/test";
import type { Plugin } from "vite";
import { everything, initial, problems, sum } from "../ch35/budget.ts";
import { runTests } from "../ch36/run-tests.ts";
import { events, locate } from "../ch42/receive.ts";
import { buildApp, LAB } from "../tools/build.ts";
import { withBrowser } from "../tools/stage.ts";
import { open, type Work } from "./board.ts";
import type { Evidence, Exception, MakeRelease, Release } from "./contract.ts";
import { D3, need, patience, withDesk, witness } from "./desk.ts";
import { HIDDEN, KNOWN, SHOWN, type Scene } from "./scenes.ts";

export const GATES = ["型別", "lint", "測試", "稽核", "端對端", "隱藏故障", "大小", "CSP", "無障礙", "錯誤還原", "決策紀錄"] as const;
export type Gate = (typeof GATES)[number];
/** did：檢查了幾件事。0 代表沒有量到，不能當作通過。 */
export type Result = { did: number; bad: string[]; note: string };
type Tools = { work: Work; browser: Browser; ship: () => Promise<Release>; make: MakeRelease; reveal: boolean };

const AXE = fs.readFileSync(path.join(LAB, "node_modules/axe-core/axe.min.js"), "utf8");
const node = (cwd: string, ...args: string[]) => spawnSync(process.execPath, args, { cwd, encoding: "utf8", maxBuffer: 1e8 });
const why = (e: unknown) => (e instanceof Error ? e.message : String(e)).split("\n").slice(0, 2).join(" ").slice(0, 400);
const read = (w: Work, name: string) => { const f = path.join(w.dir, name); need(fs.existsSync(f), `沒有 ${name}`); return fs.readFileSync(f, "utf8"); };
const sources = (w: Work) => fs.readdirSync(path.join(w.dir, "app/src"), { recursive: true, encoding: "utf8" }).filter((f) => /\.tsx?$/.test(f));

/** 一次做好幾件，最多同時四件。結果照原本的順序。 */
async function four<T>(jobs: (() => Promise<T>)[]): Promise<T[]> {
  const out: T[] = [], left = jobs.map((job, i) => async () => { out[i] = await job(); });
  await Promise.all(Array.from({ length: 4 }, async () => { for (let j = left.shift(); j; j = left.shift()) await j(); }));
  return out;
}

// ── 不必打開瀏覽器的 ────────────────────────────────────
function types({ work }: Tools): Result {
  const mine = sources(work), file = path.join(work.dir, "tsconfig.gate.json");
  // 用關卡自己的設定，不看你的 tsconfig：改鬆設定也會得到 0 個錯誤
  fs.writeFileSync(file, JSON.stringify({ extends: path.relative(work.dir, path.join(LAB, "tsconfig.base.json")), compilerOptions: { types: ["node", "vite/client"], paths: { "@app/*": ["./app/src/*"] } }, include: ["app/src", "tests", "*.ts"] }));
  try {
    const r = node(work.dir, path.join(LAB, "node_modules/typescript/bin/tsc"), "-p", file, "--listFiles"), lines = r.stdout.split("\n");
    const seen = new Set(lines.map((l) => path.basename(l.trim()))), missed = mine.filter((f) => !seen.has(path.basename(f)));
    const bad = lines.filter((l) => /error TS\d+/.test(l));
    if (r.status !== 0 && !bad.length) bad.push(`tsc 沒有正常結束：${r.stderr.slice(0, 200)}`);
    if (missed.length) bad.push(`沒有檢查到：${missed.join("、")}`);
    for (const f of mine) read(work, `app/src/${f}`).split("\n").forEach((l, i) => { if (/(:|<|\bas)\s*any\b|@ts-(ignore|expect-error|nocheck)/.test(l)) bad.push(`${f}:${i + 1} 用 any 或 @ts- 註解消音`); });
    return { did: mine.length, bad, note: `${mine.length} 個檔案` };
  } finally { fs.rmSync(file, { force: true }); }
}

function lint({ work }: Tools): Result {
  const except = JSON.parse(read(work, "exceptions.json")) as Exception[], bad: string[] = []; // 欄位在下一行檢查
  for (const e of except) if (!e.rule || !e.files?.length || (e.why ?? "").length < 10) bad.push(`例外 ${e.rule ?? "（沒有名稱）"} 要寫明檔案與原因`);
  // --no-ignore：my-* 在 .gitignore 裡，不加的話 oxlint 會跳過整個目錄
  const r = node(LAB, "node_modules/oxlint/bin/oxlint", "--no-ignore", "-c", ".oxlintrc.json", "--format", "json", `${work.root}/src`);
  const got = JSON.parse(r.stdout) as { number_of_files: number; diagnostics: { code: string; message: string; filename: string; labels: { span: { line: number } }[] }[] }; // oxlint 自己的格式
  const used = new Set<Exception>();
  for (const d of got.diagnostics) {
    const rule = d.code.replace(/^(.+)\((.+)\)$/, "$1/$2"), file = path.basename(d.filename), e = except.find((x) => x.rule === rule && x.files.includes(file));
    if (e) used.add(e); else bad.push(`${file}:${d.labels[0]?.span.line ?? "?"} ${rule}：${d.message}`);
  }
  for (const f of sources(work)) read(work, `app/src/${f}`).split("\n").forEach((l, i) => { if (/(ox|es)lint-disable/.test(l) && !/ -- \S{4,}/.test(l)) bad.push(`${f}:${i + 1} 關掉規則卻沒有寫原因（ -- 原因）`); });
  for (const e of except) if (!used.has(e)) bad.push(`例外 ${e.rule} 已經用不到，刪掉它`);
  return { did: got.number_of_files, bad, note: `${got.number_of_files} 個檔案，${except.length} 條有理由的例外` };
}

async function tests({ work }: Tools): Promise<Result> {
  const where = `${work.rel}/tests`;
  need(fs.existsSync(path.join(work.dir, "tests")), "沒有 tests/");
  const mine = await runTests(where, [work.root]).catch(() => ({ cases: [] })), bad = mine.cases.filter((c) => !c.ok).map((c) => `${c.name}：${c.why}`);
  if (!mine.cases.length) return { did: 0, bad: ["tests/ 裡沒有跑到任何測試"], note: "" };
  const v1 = await runTests(where).catch(() => ({ cases: [] })), caught = v1.cases.filter((c) => !c.ok).length;
  if (!caught) bad.push("同一批測試拿去跑 v1，沒有一條變紅。它們守不住任何一個已知問題（在 v1 上連匯入都失敗的檔案不算）");
  return { did: mine.cases.length, bad, note: `${mine.cases.length} 條，其中 ${caught} 條在 v1 上會變紅` };
}

const cells = (line: string) => line.split("|").slice(1, -1).map((c) => c.trim());
async function audit({ work, browser, ship }: Tools): Promise<Result> {
  const rows = read(work, "AUDIT.md").split("\n").filter((l) => /^\|\s*A\d+/.test(l)).map(cells), bad: string[] = [];
  const mod = (await import(pathToFileURL(path.join(work.dir, "evidence.ts")).href)) as { EVIDENCE?: Record<string, Evidence> }; // 內容在下面逐一核對
  const proof = mod.EVIDENCE ?? {}, ids = rows.map((r) => r[0]!); // 上面的篩選保證有第一格
  if (rows.length < 13) bad.push(`AUDIT.md 只有 ${rows.length} 條，v1 至少有 13 個問題`);
  const blank = rows.filter((r) => r.length < 6 || r.some((c) => !c || c === "…")).map((r) => r[0]);
  if (blank.length) bad.push(`還有空格：${blank.join("、")}`);
  if (new Set(rows.map((r) => r[5])).size !== rows.length) bad.push("「順序」不能重複：說不出誰先誰後，就還沒有排");
  const bare = ids.filter((id) => !proof[id]);
  if (bare.length) bad.push(`沒有證據：${bare.join("、")}`);
  for (const id of Object.keys(proof)) if (!ids.includes(id)) bad.push(`證據 ${id} 不在 AUDIT.md`);
  const have = ids.filter((id) => proof[id]);
  if (!have.length) return { did: 0, bad: [...bad, "一條證據都沒有"], note: "" };
  const v1 = await buildApp(), before: Release = { dir: v1.dir, version: "v1", maps: new Map(), csp: () => "", cleanup: v1.cleanup };
  const now = await ship().catch(() => null);
  const both = await four(have.map((id) => async () => {
    const e = proof[id]!, on = async (r: Release) => witness(browser, r, e).catch((x: unknown) => ({ bad: null, detail: why(x) })); // have 只留有證據的
    return { id, old: await on(before), own: now && !Object.values(KNOWN).includes(e) ? await on(now) : null };
  }));
  v1.cleanup();
  for (const { id, old, own } of both) {
    if (old.bad !== true) bad.push(`${id} 的證據在 v1 上沒有重現：${old.detail}`);
    if (own && own.bad !== false) bad.push(`${id} 在你的版本上還在：${own.detail}`);
  }
  return { did: have.length, bad, note: `${rows.length} 條，每一條都在 v1 上重現` };
}

function decision({ work }: Tools): Result {
  const text = read(work, "DECISION.md"), bad: string[] = [], parts = new Map(text.split(/^## /m).slice(1).map((p) => [p.split("\n")[0]!.trim(), p.split("\n").slice(1)] as const)); // split 至少有一段
  for (const [name, least] of [["決定", 0], ["事實", 2], ["沒選", 1], ["代價", 1], ["推翻條件", 2], ["刻意不做", 3]] as const) {
    const lines = parts.get(name), items = (lines ?? []).filter((l) => /^- \S/.test(l));
    if (!lines?.some((l) => l.trim())) bad.push(`沒有「## ${name}」，或裡面是空的`);
    else if (items.length < least) bad.push(`「${name}」至少要 ${least} 條，現在 ${items.length} 條`);
    if (name === "刻意不做") for (const l of items) if (!/：\S{6,}/.test(l)) bad.push(`「${l.slice(2, 22)}」沒有寫理由（做什麼：為什麼不做）`);
  }
  const words = text.match(/\p{Script=Han}|[\p{L}\p{N}]+/gu)?.length ?? 0;
  if (words < 300 || words > 900) bad.push(`${words} 字。一頁大約是 300 到 900 字`);
  if (/…|＿|TODO/.test(text)) bad.push("還有沒填的地方");
  return { did: parts.size, bad, note: `${words} 字` };
}

// ── 用要上線的那一份 ────────────────────────────────────
async function play(list: Scene[], { browser, ship, reveal }: Tools, hidden: boolean): Promise<Result> {
  const r = await ship();
  const out = await four(list.map((s) => async () => {
    try { await withDesk(browser, r, s.setup ?? {}, async (d) => { await s.run(d); need(!d.errors.length, `主控台有沒接住的錯誤：${d.errors[0]}`); }); return ""; }
    catch (e) { return `${s.name}｜${why(e)}${hidden && reveal ? `（做法：${s.how}）` : ""}`; }
  }));
  return { did: out.length, bad: out.filter(Boolean), note: `${list.length} 個情境` };
}
async function endToEnd(t: Tools): Promise<Result> {
  const r = await t.ship(), shown = await play(SHOWN, t, false);
  const known = await four(Object.entries(KNOWN).map(([id, e]) => async () => {
    try { const x = await witness(t.browser, r, e); return x.bad ? `${id} 還在：${e.title}｜${x.detail}` : ""; } catch (x) { return `${id} 量不到：${why(x)}`; }
  }));
  return { did: shown.did + known.length, bad: [...shown.bad, ...known.filter(Boolean)], note: `調整時段 ${shown.did} 個情境，已知問題 ${known.length} 條` };
}

async function size({ work, browser, ship }: Tools): Promise<Result> {
  const r = await ship(), text = read(work, "DECISION.md"), limit = Number(/^- 預算：\s*([\d.]+)\s*kB/m.exec(text)?.[1]);
  need(limit > 0, "DECISION.md 裡找不到「- 預算：<數字> kB」");
  // 從網路量：不管檔案怎麼切、是不是伺服器產生的頁面，算的都是「打開頁面、什麼都不按」真的下載的檔案
  const loaded = await withDesk(browser, r, {}, async (d) => {
    const got = new Set<string>();
    d.page.on("response", (x) => { if (x.request().resourceType() === "script" && x.ok()) got.add(new URL(x.url()).pathname.slice(1)); });
    await d.open("/", 6); await d.live();
    return got;
  });
  const files = everything(r.dir).filter((f) => loaded.has(f.name)), bad: string[] = [];
  if (!files.length) return { did: 0, bad: ["頁面沒有載入任何 JavaScript 檔，這個 0 不可信"], note: "" };
  const html = fs.existsSync(path.join(r.dir, "index.html")), now = Math.max(sum(files), html ? sum(initial(r.dir)) : 0);
  if (html) bad.push(...problems(r.dir, { initial: limit, forbid: ["會議室使用率"] })); // Ch 35 的預算工具
  else if (now > limit) bad.push(`首頁 ${now.toFixed(1)} kB，超過 ${limit} kB`);
  if (limit > now * 1.1 + 1) bad.push(`實際 ${now.toFixed(1)} kB，上限卻訂 ${limit} kB。多出來的空間會在沒人注意時用掉`);
  if (limit > 75 && !/超過 75 kB 的理由：.{10,}/.test(text)) bad.push("上限超過 Ch 35 訂的 75 kB，要在 DECISION.md 寫「超過 75 kB 的理由：」");
  return { did: files.length, bad, note: `首頁 ${now.toFixed(1)} kB，上限 ${limit} kB；全部 ${sum(everything(r.dir)).toFixed(1)} kB` };
}

async function csp({ browser, ship }: Tools): Promise<Result> {
  const r = await ship(), policy = r.csp("bm9uY2U="), bad: string[] = [];
  const rules = new Map(policy.split(";").map((p) => p.trim().split(/\s+/)).filter((p) => p[0]).map(([k, ...v]) => [k!, v] as const)); // 上一步濾掉空的
  const script = rules.get("script-src") ?? rules.get("default-src") ?? [], named = script.some((v) => /^'(sha\d+|nonce)-/.test(v));
  if (!script.length) return { did: 0, bad: ["沒有 script-src，等於沒有政策"], note: "" };
  if (!named) bad.push("script-src 沒有用雜湊或 nonce 指名可以執行的檔案");
  for (const v of script) if (v === "'unsafe-eval'" || (v === "'unsafe-inline'" && !named) || (/^(\*|https?:|data:|blob:)/.test(v) && !script.includes("'strict-dynamic'"))) bad.push(`script-src 有 ${v}`);
  if (!rules.has("object-src") && !rules.has("default-src")) bad.push("沒有 object-src"); if (!rules.has("base-uri")) bad.push("沒有 base-uri");
  await withDesk(browser, r, {}, async (d) => {
    await d.open("/", 6);
    await d.page.locator('[data-room="seoul"] [data-start="16:00"]').click(); await d.box("title").fill("面談"); await d.box("submit").click();
    await d.until("有政策時訂得到", async () => (await d.text("message")).includes("訂好了"));
    await d.adjust(6); await d.set("tokyo", "17:00", "18:00"); await d.save(); await d.closed("有政策時改得成");
    await d.box("report").click(); await d.until("有政策時報表打得開", async () => (await d.text("report-text")).includes("Seoul"));
    const blocked = await d.page.evaluate<string[]>("__blocked"); if (blocked.length) bad.push(`正常操作就有 ${blocked.length} 筆違規：${blocked[0]}`);
    const ran = await d.page.evaluate(() => new Promise<boolean>((done) => { // 假裝某個元件把資料當成 HTML
      const box = document.createElement("div"); document.body.append(box);
      try { box.innerHTML = '<img src="/no-such.png" onerror="globalThis.__hacked = 1">'; } catch { return done(false); } // Trusted Types 直接丟例外
      box.querySelector("img")!.addEventListener("error", () => done("__hacked" in globalThis)); // 圖片真的載入失敗了，才輪到判斷
    }));
    if (ran) bad.push("把資料當 HTML 放進頁面時，裡面的 onerror 執行了");
  });
  await withDesk(browser, r, {}, async (d) => { // 假裝伺服器送出的 HTML 被塞了一段
    await d.page.route((u) => u.pathname === "/", async (route) => { const res = await route.fetch(); await route.fulfill({ response: res, body: (await res.text()).replace(/<body[^>]*>/, (b) => `${b}<script>globalThis.__hacked = 1</script>`) }); });
    await d.open("/", 6);
    if (await d.page.evaluate(() => "__hacked" in globalThis)) bad.push("HTML 裡多出來的內嵌腳本執行了");
  });
  return { did: rules.size, bad: [...new Set(bad)], note: bad.length ? "" : "正常操作 0 筆違規，兩種注入都沒有執行" };
}

async function a11y({ browser, ship }: Tools): Promise<Result> {
  const r = await ship(), bad: string[] = []; let did = 0, stops = 0;
  const look = async (d: { page: import("@playwright/test").Page }, state: string) => {
    await d.page.evaluate(AXE);
    const got = await d.page.evaluate(async () => {
      const x = await (globalThis as unknown as { axe: { run: (c: object, o: object) => Promise<{ violations: { id: string; nodes: { target: string[] }[] }[]; passes: unknown[] }> } }).axe // 剛剛才注入
        .run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] });
      return { bad: x.violations.map((v) => `${v.id}（${v.nodes[0]?.target.join(" ")}）`), ran: x.passes.length };
    });
    need(got.ran > 0, "axe 一條規則都沒有跑到"); did += got.ran; bad.push(...got.bad.map((b) => `${state}：${b}`));
  };
  await withDesk(browser, r, {}, async (d) => {
    await d.open("/", 6); await look(d, "板子");
    await d.page.locator("body").press("Home").catch(() => {});
    for (; stops < 150 && !(await d.page.evaluate(() => document.activeElement?.id === "title")); stops++) await d.page.keyboard.press("Tab");
    if (stops === 150) bad.push("按 150 次 Tab 還走不到表單的主旨");
    const handle = d.page.locator('[data-adjust="6"]').filter({ visible: true }).first();
    await d.until('[data-adjust="6"] 出現', () => handle.count());
    await handle.click(); // 不拖曳也要能用滑鼠完成（WCAG 2.5.7）
    await d.until("點一下就打開調整的畫面", () => d.box("adjust").count()); await look(d, "調整的對話框");
    await d.set("tokyo", "15:30", "16:30"); await d.save(); await d.until("撞到時段的說明", () => d.message()); await look(d, "撞到時段");
    did++;
  });
  await withDesk(browser, r, {}, async (d) => { d.hold(`GET /api/bookings?date=${D3}`, "refuse"); await d.open(`/?date=${D3}`); await d.until("讀不到的說明", () => d.page.evaluate(() => /讀不到|無法|失敗/.test(document.body.innerText))); await look(d, "讀不到"); });
  return { did, bad, note: `四種畫面，axe 通過 ${did - 1} 條；按 ${stops} 次 Tab 走到表單` };
}

const SECRET = ["供應商來訪", "yijun@example.com", D3];
/** 讓 MyList 一畫就丟例外。塞在同一行，行號才不會跑掉。 */
const crash = (): Plugin => { let hit = false; return {
  name: "crash", enforce: "pre",
  transform(code, id) { if (!id.endsWith("/src/MyList.tsx")) return; const out = code.replace(/function MyList\([^\n]*\{\n/, (l) => `${l.slice(0, -1)} if (globalThis.__break) throw new Error('壞了 "${SECRET.join(" ")}"');\n`); hit = out !== code; return { code: out, map: null }; },
  buildEnd(e) { if (!e && !hit) throw new Error("src/MyList.tsx 裡找不到 function MyList(…) {，關卡放不進故障"); },
}; };
async function recovery({ work, browser, make }: Tools): Promise<Result> {
  const r = await make({ root: work.root, plugins: [crash()] }), bad: string[] = [];
  try {
    if (!r.maps.size) return { did: 0, bad: ["release() 沒有交出 source map，堆疊還原不了"], note: "" };
    if (fs.readdirSync(r.dir, { recursive: true, encoding: "utf8" }).some((f) => f.endsWith(".map"))) bad.push("要部署的目錄裡還有 .map");
    for (const f of everything(r.dir)) if (/sourceMappingURL=/.test(fs.readFileSync(path.join(r.dir, f.name), "utf8"))) bad.push(`${f.name} 指出了 source map 的位置`);
    return await withDesk(browser, r, {}, async (d) => {
      await d.page.addInitScript("globalThis.__break = true");
      await d.open("/", 5);
      need(await d.box("submit").count(), "清單壞掉，連訂房表單也不見了");
      const got = () => events(d.server.reports);
      await d.until("收到 MyList 的錯誤回報", () => got().length);
      const e = got()[0]!, own = locate(e.frames, r.maps).filter((p) => p.own)[0]; // 上一行等到了
      if (own?.file !== "app/src/MyList.tsx" || !own.text.includes("function MyList")) bad.push(`還原到 ${own ? `${own.file}:${own.line}` : "不了任何自己的檔案"}，應該是 app/src/MyList.tsx`);
      if (e.version !== r.version) bad.push(`回報的版本是「${e.version}」，這次發布的是「${r.version}」`);
      const leaked = SECRET.filter((s) => JSON.stringify(d.server.reports).includes(s)); if (leaked.length) bad.push(`回報裡帶著 ${leaked.join("、")}`);
      const before = got().reduce((n, x) => n + x.count, 0);
      await d.page.evaluate(() => { void Promise.reject(new Error("沒有人接的 Promise")); });
      await d.until("沒接住的 Promise 也要回報", () => got().reduce((n, x) => n + x.count, 0) > before);
      return { did: 5, bad, note: `壓縮後的堆疊還原到 ${own?.file}:${own?.line}，版本 ${e.version}` };
    });
  } finally { r.cleanup(); }
}

const RUN: Record<Gate, (t: Tools) => Result | Promise<Result>> = {
  型別: types, lint, 測試: tests, 稽核: audit, 端對端: endToEnd, 隱藏故障: (t) => play(HIDDEN, t, true), 大小: size, CSP: csp, 無障礙: a11y, 錯誤還原: recovery, 決策紀錄: decision,
};

export async function gate(given: string | undefined, { only = [], reveal = false, browser }: { only?: string[]; reveal?: boolean; browser?: Browser } = {}): Promise<Map<Gate, Result>> {
  const results = new Map<Gate, Result>(), work = open(given);
  let made: Promise<Release> | undefined;
  const run = async (b: Browser) => {
    const { release: make } = (await import(pathToFileURL(path.join(work.dir, "release.ts")).href)) as { release: MakeRelease }; // contract.ts 規定的匯出
    const ship = () => (made ??= make({ root: work.root })); // 打包一次，後面每一關測的是同一份
    for (const g of GATES) if (!only.length || only.includes(g)) {
      try { results.set(g, await RUN[g]({ work, browser: b, ship, make, reveal })); } catch (e) { results.set(g, { did: 0, bad: [why(e)], note: "" }); }
    }
  };
  try { await (browser ? run(browser) : withBrowser(run)); } finally { (await made?.catch(() => null))?.cleanup(); work.cleanup(); }
  return results;
}
export const passed = (r: Result | undefined): boolean => !!r && r.did > 0 && r.bad.length === 0;

if (import.meta.main) {
  const args = process.argv.slice(2), at = args.indexOf("--only"), only = at >= 0 ? (args[at + 1] ?? "").split(",") : [], dir = args.find((a, i) => !a.startsWith("--") && !(at >= 0 && i === at + 1));
  const unknown = only.filter((g) => !(GATES as readonly string[]).includes(g));
  if (unknown.length) { console.error(`沒有這一關：${unknown.join("、")}。有的是 ${GATES.join("、")}`); process.exit(2); }
  if (args.includes("--hurry")) patience.ms = 1500;
  let results = new Map<Gate, Result>();
  try { results = await gate(dir, { only, reveal: args.includes("--reveal") }); } catch (e) { console.log(why(e)); }
  for (const g of GATES) {
    const r = results.get(g);
    console.log(`${passed(r) ? "通過" : r ? "失敗" : "沒跑"}  ${g}${r?.note ? `：${r.note}` : ""}`);
    if (r && !passed(r)) for (const b of r.bad.length ? r.bad.slice(0, 6) : ["什麼都沒有檢查到"]) console.log(`      ${b}`);
    if (r && r.bad.length > 6) console.log(`      還有 ${r.bad.length - 6} 項`);
  }
  const ok = GATES.filter((g) => passed(results.get(g))).length, all = ok === GATES.length;
  console.log(`${ok}/${GATES.length} 關通過。${all ? "可以上線" : "不能上線"}`);
  process.exitCode = all ? 0 : 1;
}
