// 練習 B 驗收。用法：node practice-b/check.mjs practice-b/mine [--api] [--only 文字]
// 目錄裡要有 flow.json、wireframe.md、errors.csv、public/。--api 改用該目錄的 slots-api.mjs 當後端，只跑瀏覽器檢查。
import fs from "node:fs";
import path from "node:path";
import { execFile } from "node:child_process";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright";
import { start, validate, ROOMS } from "../app/server.mjs";
import { lint } from "../ch11/lint_flow.mjs";
import { strings } from "../ch13/lint_words.mjs";

const AXE = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const LATENCY = 150; // 後端寫入的延遲；verify.mjs 另外用 800 ms 再測一次
const bob = (room, date, a, b) => ({ room, title: "別人的會", date, start: a, end: b, owner: "bob" });
const FULL = [["08:00", "12:00"], ["12:00", "16:00"], ["16:00", "20:00"]];
const TIME = /(\d\d:\d\d)\s*[–—~-]\s*(\d\d:\d\d)/;

// ── 文件：三份交付物彼此對得上嗎 ──
function csv(text) { // 每行四格，內容不可有半形逗號
  const [head, ...rows] = text.trim().split("\n").map((l) => l.split(",").map((x) => x.trim()));
  return rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
}
export const docs = {
  "流程圖沒有死路": (dir) => {
    const flow = JSON.parse(fs.readFileSync(path.join(dir, "flow.json"), "utf8")), bad = lint(flow);
    const kinds = Object.values(flow.states).map((s) => s.kind), errors = kinds.filter((k) => k === "error").length;
    return [!bad.length && errors >= 6 && kinds.includes("wait"), bad.length ? `${bad.length} 個問題，第一個：${bad[0].join(" ")}` : `${kinds.length} 個狀態，錯誤 ${errors} 個（至少 6 個）`];
  },
  "每個錯誤狀態都有文案": (dir) => {
    const flow = JSON.parse(fs.readFileSync(path.join(dir, "flow.json"), "utf8"));
    const need = Object.keys(flow.states).filter((s) => flow.states[s].kind === "error");
    const rows = csv(fs.readFileSync(path.join(dir, "errors.csv"), "utf8")), pub = path.join(dir, "public");
    const said = fs.readdirSync(pub).filter((f) => /\.(html|js)$/.test(f)).flatMap((f) => strings(path.join(pub, f)).map(([, s]) => s));
    const bad = need.filter((s) => !rows.some((r) => r.state === s)).map((s) => `缺「${s}」`);
    for (const r of rows) {
      if (!need.includes(r.state)) bad.push(`流程圖沒有「${r.state}」`);
      else if (!r.next_step || !r.focus) bad.push(`「${r.state}」沒寫下一步或焦點`);
      else if (!r.screen_text || !said.some((s) => s.includes(r.screen_text))) bad.push(`畫面上沒有「${r.screen_text}」這句`);
    }
    return [!bad.length && rows.length > 0, bad.length ? `${bad.length} 個問題，第一個：${bad[0]}` : `${rows.length} 列，每一句都在 public 裡找得到`];
  },
  "線框稿至少三張": (dir) => {
    const n = [...fs.readFileSync(path.join(dir, "wireframe.md"), "utf8").matchAll(/^```[^\n]*\n([\s\S]*?)^```/gm)].filter((m) => m[1].trim().split("\n").length >= 5).length;
    return [n >= 3, `${n} 張`];
  },
};

// ── 瀏覽器：每一項用自己的伺服器與頁面，互不影響 ──
class Bench {
  constructor(page, url) { this.page = page; this.url = url; this.log = []; page.on("request", (r) => this.log.push([r.method(), new URL(r.url()).pathname])); page.on("response", async (r) => { if (r.request().method() === "GET" && /\/api\//.test(r.url())) if (/別人的會|客戶簡報|一對一/.test(await r.text().catch(() => ""))) this.leak = true; }); }
  posts() { return this.log.filter(([m]) => m === "POST").length; }
  async take(...list) { for (const b of list) { const r = await fetch(this.url + "/api/bookings", { method: "POST", body: JSON.stringify(b) }); if (r.status !== 201) throw new Error(`準備資料失敗 ${r.status}`); } }
  async day(date) { return (await fetch(`${this.url}/api/bookings?date=${date}`)).json(); }
  async open(p = "/book.html") { await this.page.goto(this.url + p, { waitUntil: "networkidle" }); }
  async fill(v) { // 填完離開最後一欄，讓 change 事件發生
    for (const [k, x] of Object.entries(v)) await (k === "room" ? this.page.selectOption("#room", x) : this.page.fill(`[name=${k}]`, x));
    await this.page.evaluate(() => document.activeElement.blur());
  }
  async offers(ms = 1500) { // #slots 裡看得到、而且寫著時段的按鈕
    const read = () => this.page.locator("#slots button:visible").allTextContents().catch(() => []);
    for (let t = 0; t < ms; t += 50) { if ((await read()).length) break; await this.page.waitForTimeout(50); }
    return (await read()).map((text) => ({ text: text.trim(), room: ROOMS.find((r) => text.includes(r.name))?.id, start: text.match(TIME)?.[1], end: text.match(TIME)?.[2] }));
  }
  async submit() { // 兩件事一起等：分開等的話，按不到按鈕時，等回應的那個逾時沒有人接，整支腳本會中斷
    const [r] = await Promise.all([this.page.waitForResponse((x) => x.request().method() === "POST", { timeout: 6000 }), this.page.click("#submit")]); return r.status();
  }
  live() { return this.page.evaluate(() => ["[role=status], [role=alert]", "[aria-live]"].map((q) => [...document.querySelectorAll(q)].map((e) => e.textContent.trim()).filter(Boolean).join("｜")).find(Boolean) ?? ""); }
  form() { return this.page.evaluate(() => Object.fromEntries([...document.querySelectorAll("#f [name]")].map((e) => [e.name, e.value]))); }
  focus() { return this.page.evaluate(() => { const e = document.activeElement; return e.closest("#slots") ? "#slots" : e.id ? `#${e.id}` : e.tagName.toLowerCase(); }); }
}
const legal = (list, day, date) => list.filter((s) => !s.room || !s.start || validate({ ...s, title: "x", date }, day)).map((s) => s.text);
const TOKYO = { room: "tokyo", title: "提案", date: "12/3", start: "14:00", end: "15:00" }; // 撞到 bob 的客戶簡報 14:00–16:00

export const live = {
  "UX-08 只有一個主要按鈕": async (b) => {
    await b.open(); await b.fill(TOKYO); await b.offers();
    const look = await b.page.locator("main button:visible, main input[type=reset]:visible").evaluateAll((e) => e.map((x) => [x.id === "submit", x.textContent.trim().slice(0, 12), getComputedStyle(x).backgroundColor]));
    const main = look.find(([m]) => m)?.[2], twins = look.filter(([m, , c]) => !m && c === main).map(([, t]) => t);
    return [Boolean(main) && !twins.length, twins.length ? `和「訂會議室」一樣顯眼：${twins.join("、")}` : `衝突時畫面上 ${look.length} 個按鈕，主要的 1 個`];
  },
  "UX-09 選項寫出容量與設備": async (b) => {
    await b.open(); const text = await b.page.locator("#room option").allTextContents();
    const miss = ROOMS.flatMap((r) => { const t = text.find((x) => x.includes(r.name)) ?? ""; return [`${r.capacity} 人`, ...(r.equipment.length ? r.equipment : ["無設備"])].filter((w) => !t.replace(/(\d)人/, "$1 人").includes(w)).map((w) => `${r.name} 缺 ${w}`); });
    return [!miss.length, miss.length ? miss.join("、") : text.slice(1).join("｜")];
  },
  "UX-10 送出前就看到替代時段": async (b) => {
    await b.open(); await b.fill(TOKYO); const o = await b.offers(), said = await b.live();
    const other = o.some((s) => s.room !== "tokyo" && s.start === "14:00"), later = o.some((s) => s.room === "tokyo" && s.start !== "14:00");
    return [b.posts() === 0 && other && later && /有人訂/.test(said), o.length ? `${o.map((s) => s.text.replace(/（.*/, "")).join("、")}${/有人訂/.test(said) ? "" : "；狀態訊息沒說有人訂了"}` : "沒有替代時段"];
  },
  "UX-10 給的每一個時段都訂得到": async (b) => {
    const bad = []; let n = 0;
    for (const v of [TOKYO, { ...TOKYO, room: "taipei", date: "12/4", start: "14:30", end: "17:30" }, { ...TOKYO, start: "15:15", end: "19:15" }, { ...TOKYO, room: "seoul", date: "12/4", start: "8:00", end: "10:00" }]) {
      await b.open(); await b.fill(v); const date = v.date === "12/3" ? "2026-12-03" : "2026-12-04", o = await b.offers(); n += o.length;
      if (!o.length) bad.push(`${v.room} ${v.start}–${v.end} 沒有替代`);
      bad.push(...legal(o, await b.day(date), date));
    }
    return [!bad.length, bad.length ? `訂不到：${bad.join("、")}` : `四種衝突共 ${n} 個，都通過後端規則`];
  },
  "選了替代時段再訂下": async (b) => {
    await b.open(); await b.fill(TOKYO); const o = await b.offers(); if (!o.length) return [false, "沒有替代時段"];
    await b.page.locator("#slots button:visible").first().click(); await b.page.waitForTimeout(100);
    const f = await b.form(), early = b.posts(), at = await b.focus();
    if (f.title !== "提案" || f.room !== o[0].room || f.start !== o[0].start || early || at === "body") return [false, `主旨「${f.title}」、${f.room} ${f.start}、已送出 ${early} 次、焦點 ${at}`];
    const s = await b.submit(); return [s === 201, `填好、主旨還在、焦點 ${at}，按下後 ${s === 201 ? "訂到" : s}`];
  },
  "送出瞬間被搶走，連續兩次": async (b) => {
    await b.open(); await b.fill({ ...TOKYO, date: "12/7" }); await b.page.waitForTimeout(200); await b.take(bob("tokyo", "2026-12-07", "14:00", "15:00"));
    const seen = [];
    for (let i = 0; i < 2; i++) {
      if (await b.submit() !== 409) return [false, "後端沒有回 409"];
      const o = await b.offers(), at = await b.focus(), f = await b.form(), bad = legal(o, await b.day("2026-12-07"), "2026-12-07");
      if (!o.length || bad.length || at !== "#slots" || f.title !== "提案") return [false, `第 ${i + 1} 次：替代 ${o.length} 個、過期的 ${bad.length} 個、焦點 ${at}、主旨「${f.title}」`];
      if (!/沒訂到|沒有訂到/.test(await b.live())) return [false, "訊息沒說還沒訂到"];
      seen.push(o.length); await b.page.locator("#slots button:visible").first().click();
      if (!i) await b.take(bob(o[0].room, "2026-12-07", o[0].start, o[0].end));
    }
    const s = await b.submit(); return [s === 201, `兩次都給新的選擇（${seen.join("、")} 個），第三次 ${s === 201 ? "訂到" : s}`];
  },
  "這一間整天滿：只列別間": async (b) => {
    await b.take(...FULL.map(([x, y]) => bob("seoul", "2026-12-08", x, y))); await b.open(); await b.fill({ ...TOKYO, room: "seoul", date: "12/8" });
    const o = await b.offers(); return [o.length > 0 && o.every((s) => s.room !== "seoul"), o.map((s) => s.text.replace(/（.*/, "")).join("、") || "沒有替代時段"];
  },
  "每一間都滿：說出來並給出路": async (b) => {
    await b.take(...ROOMS.flatMap((r) => FULL.map(([x, y]) => bob(r.id, "2026-12-08", x, y)))); await b.open(); await b.fill({ ...TOKYO, date: "12/8" });
    await b.page.waitForTimeout(500); const said = await b.live(), o = (await b.offers(50)).filter((s) => s.start);
    return [/沒有空檔/.test(said) && !o.length, !/沒有空檔/.test(said) ? "沒有說「沒有空檔」" : o.length ? `列出訂不到的 ${o[0].text}` : said];
  },
  "超過 4 小時、營業時間外：不給假的選擇": async (b) => {
    const out = [];
    for (const [x, y, field] of [["9:00", "14:30", "end"], ["19:30", "20:30", "start"]]) {
      await b.open(); await b.fill({ ...TOKYO, start: x, end: y }); await b.page.waitForTimeout(400);
      const o = legal(await b.offers(50), await b.day("2026-12-03"), "2026-12-03"); await b.submit(); await b.page.waitForTimeout(100);
      const mark = await b.page.locator("[aria-invalid=true]").evaluateAll((e) => e.map((n) => n.name)); if (o.length || !mark.includes(field)) out.push(`${x}–${y}：${o.length ? `列出 ${o[0]}` : `沒標出 ${field}`}`);
    }
    return [!out.length, out.join("；") || "兩種都標在對的欄位"];
  },
  "查不到占用時仍然能訂": async (b) => {
    const get = (r) => (r.request().method() === "GET" ? r.abort() : r.continue());
    await b.page.route("**/api/slots*", get); await b.page.route("**/api/bookings*", get);
    await b.open(); await b.fill({ ...TOKYO, date: "12/7" }); await b.page.waitForTimeout(300); const said = await b.live(), s = await b.submit();
    return [s === 201 && /查不到/.test(said), s !== 201 ? `送出得到 ${s}` : /查不到/.test(said) ? said : "訂得到，但沒有告訴使用者查不到占用"];
  },
  "先問的答案晚到，不能蓋掉新的": async (b) => {
    let first = true; const slow = async (r) => { if (r.request().method() === "GET" && /12-03/.test(r.request().url())) { first = false; await new Promise((ok) => setTimeout(ok, 250)); } await r.continue().catch(() => {}); };
    await b.page.route("**/api/slots*", slow); await b.page.route("**/api/bookings*", slow);
    await b.open(); await b.fill(TOKYO); await b.fill({ date: "12/7" }); await b.page.waitForTimeout(1500); // 12/3 的查詢最多串三個請求，要等它們全部回來
    const o = await b.offers(50); return [!first && !o.length, first ? "填完四欄沒有查詢" : o.length ? "12/7 是空的，卻出現 12/3 的替代時段" : "12/7 的畫面沒有舊答案"];
  },
  "回應遺失後重送：認得出是自己訂的": async (b) => {
    let lost = false; await b.page.route("**/api/bookings", async (r) => { if (r.request().method() !== "POST" || lost) return r.continue(); lost = true; await r.fetch(); await r.abort(); });
    await b.open(); await b.fill({ ...TOKYO, date: "12/7" }); await b.page.click("#submit"); await b.page.waitForTimeout(600);
    await b.page.click("#submit"); await b.page.waitForTimeout(700); const said = await b.live();
    return [/你(自己)?已經訂/.test(said), said || "沒有任何訊息"];
  },
  "送出中改了欄位：訊息說的是真的訂到的那一間": async (b) => {
    await b.open(); await b.fill({ ...TOKYO, date: "12/7" }); await b.page.waitForTimeout(200); await b.page.click("#submit"); await b.page.selectOption("#room", "seoul"); await b.page.waitForTimeout(500);
    const said = await b.live(), real = (await b.day("2026-12-07"))[0]?.room; return [real === "tokyo" && /Tokyo/.test(said), `後端訂到 ${real}，畫面說「${said.slice(0, 14)}…」`];
  },
  "只用鍵盤選替代時段": async (b) => {
    await b.open(); const p = b.page; await p.focus("#room"); await p.keyboard.type("Tokyo");
    for (const t of ["鍵盤", "12/3", "14:00", "15:00"]) { await p.keyboard.press("Tab"); await p.keyboard.type(t); }
    let n = 0; const to = async (want) => { for (let i = 0; i < 30; i++) { if (await p.evaluate((w) => document.activeElement.matches(w), want)) return true; await p.keyboard.press("Tab"); n++; await p.waitForTimeout(60); } return false; };
    await p.keyboard.press("Tab"); await b.offers(); // 離開最後一欄，等選項出現
    if (!await to("#slots button")) return [false, "按 30 次 Tab 走不到替代時段"];
    await p.keyboard.press("Enter"); if (!await to("#submit")) return [false, "選了之後走不回送出按鈕"];
    const r = p.waitForResponse((x) => x.request().method() === "POST", { timeout: 3000 }).catch(() => null); await p.keyboard.press("Enter");
    return [(await r)?.status() === 201, `離開最後一欄後按 ${n} 次 Tab，訂到了`];
  },
  "衝突畫面：axe、320 px、讀得出來": async (b) => {
    await b.page.setViewportSize({ width: 320, height: 700 }); await b.open(); await b.fill(TOKYO); await b.offers(); await b.page.addScriptTag({ path: AXE });
    const v = await b.page.evaluate(async () => (await window.axe.run()).violations.map((x) => x.id)), w = await b.page.evaluate(() => document.documentElement.scrollWidth);
    return [!v.length && w <= 320, `axe ${v.length} 條${v.length ? `（${v.join("、")}）` : ""}，320 px 寬時內容 ${w} px`];
  },
  "UX-18 沒有預約時不是空白": async (b) => {
    for (const id of [1, 3]) await fetch(`${b.url}/api/bookings/${id}?user=alice`, { method: "DELETE" });
    await b.open("/mine.html"); const t = await b.page.evaluate(() => document.querySelector("main").innerText.replace(/\s+/g, " ")); return [/沒有預約/.test(t), t.slice(0, 40)];
  },
};

export async function runLive(browser, dir, { only, factory = start, jobs = 5 } = {}) {
  const todo = Object.entries(live).filter(([n]) => !only || only.some((w) => n.includes(w))), out = new Map(); let leak = false;
  const names = todo.map(([n]) => n);
  await Promise.all(Array.from({ length: jobs }, async () => {
    for (let t; (t = todo.shift());) {
      const srv = await factory({ publicDir: path.resolve(dir, "public"), latency: LATENCY }), ctx = await browser.newContext({ viewport: { width: 1000, height: 800 } });
      const page = await ctx.newPage(); page.setDefaultTimeout(4000); const b = new Bench(page, srv.url);
      out.set(t[0], await t[1](b).catch((e) => [false, `做不下去：${e.message.split("\n")[0].slice(0, 70)}`]));
      leak ||= Boolean(b.leak); await ctx.close(); await srv.close();
    }
  }));
  return { rows: names.map((n) => [n, ...out.get(n)]), leak };
}
export const runDocs = (dir) => Object.entries(docs).map(([n, f]) => { try { return [n, ...f(dir)]; } catch (e) { return [n, false, `讀不到：${e.message.split("\n")[0].slice(0, 60)}`]; } });

// 前面章節的檢查，原封不動拿來用：不能把修好的東西弄壞。
export const reuse = async (dir) => {
  const pub = path.join(dir, "public"), run = (...a) => new Promise((ok) => execFile("node", a, (e, so) => ok([!e, so])));
  const [v, w, c, x] = await Promise.all([run("ch12/verify.mjs", "--public", pub), run("ch13/lint_words.mjs", "--public", pub), run("ch13/coverage.mjs", pub), run("ch14/axe.mjs", pub)]);
  const last = (s) => s.trim().split("\n").at(-1).trim(), lost = v[1].split("\n").filter((l) => l.includes("沒過 ")).slice(0, -1).map((l) => l.trim().split("｜")[0].replace(/^沒過\s*/, ""));
  return [["Ch 12 的 11 項行為（UX-02～07、17、鍵盤）", v[0], lost.join("、") || last(v[1])], ["Ch 13 的用詞（UX-01、16）", w[0], last(w[1])], ["Ch 13 的錯誤覆蓋率（UX-03）", c[0], last(c[1]).split("：").at(-1)], ["Ch 14 的文字對比（UX-11）", /不足 0 處/.test(x[1]), last(x[1]).split("：").at(-1)]];
};

if (import.meta.main) {
  const dir = process.argv[2], api = process.argv.includes("--api"), o = process.argv.indexOf("--only"), only = o > 0 ? [process.argv[o + 1]] : undefined;
  if (!dir || !fs.existsSync(path.join(dir, "public"))) { console.error("用法：node practice-b/check.mjs practice-b/mine（裡面要有 public/）"); process.exit(2); }
  const factory = api ? (await import(pathToFileURL(path.resolve(dir, "slots-api.mjs")))).startWithSlots : start;
  const browser = await chromium.launch();
  const [r, old] = await Promise.all([runLive(browser, dir, { only, factory }), api || only ? [] : reuse(dir)]);
  await browser.close();
  const rows = [...(api || only ? [] : runDocs(dir)), ...r.rows, ...old], bad = rows.filter(([, ok]) => !ok).length;
  console.log(`${dir}（後端：${api ? "有 /api/slots" : "只有原本的 app"}）`);
  for (const [n, ok, note] of rows) console.log(`  ${ok ? "過  " : "沒過"} ${n}｜${note}`);
  console.log(`  提醒｜別人的會議主旨送到瀏覽器：${r.leak ? "有" : "沒有"}`);
  console.log(`  ${bad ? "FAIL" : "PASS"}：${rows.length} 項，沒過 ${bad} 項`);
  process.exitCode = bad ? 1 : 0;
}
