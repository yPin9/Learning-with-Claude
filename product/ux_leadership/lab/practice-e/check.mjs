// 練習 E 驗收：把你的 gate.mjs 當成黑盒子，餵它該過與不該過的東西，看結束碼與 --json 的內容。
// 用法：node practice-e/check.mjs practice-e/mine/gate.mjs [--quick | --sample] [--only 文字] [--jobs 5]
//   不加參數是完整版，每一種都跑滿九類，所以看得出還有誰抓到；約三分鐘
//   --quick 只跑「該紅該綠」與「判斷規則」；--sample 給 run.sh 用：每類弄壞一種，而且只跑該負責的那一類
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFile } from "node:child_process";
import { build } from "./build_v2.mjs";

const LAB = path.join(import.meta.dirname, "..");
const J = "book.js", R = "rooms.js", M = "messages.js", CSS = "style.css", UP = "upgrade.html";
// [弄壞什麼, 檔案, 原文, 改成, 該抓到的類別, 1＝每類挑一種，給 --sample 用]
const BREAK = [
  ["訂房程式有語法錯誤", J, "const read =", "const const read =", "page"],
  ["刪掉「我的預約」頁", "mine.html", null, null, "page", 1],
  ["圖片拿掉 alt", R, 'img.alt = "";', "", "axe"],
  ["說明文字改淡灰", CSS, "--color-text-muted: #55606d", "--color-text-muted: #a0a7af", "axe"],
  ["按鈕換成漸層底色", CSS, "background: var(--color-action);", "background: linear-gradient(90deg, #9ec5ff, #c9b8ff);", "axe", 1],
  ["label 換成 placeholder", "rooms.html", '<label for="q">用名稱找會議室</label>\n  <input', '<input placeholder="用名稱找會議室"', "control"],
  ["錯誤說明沒接到欄位", "book.html", ' aria-describedby="date-help date-err"', "", "control"],
  ["合併時忘了改數法", R, "cards.filter((c) => !c.hidden).length", "list.children.length", "control", 1],
  ["拿掉圖片的最大寬度", CSS, ".card img { max-width: 100%; height: auto; }", "", "control"],
  ["拿掉焦點框", CSS, /$/, "\n:focus-visible { outline: none; }\n", "walk", 1],
  ["底部加固定橫幅", CSS, /$/, "\nbody::after { content: ''; position: fixed; inset: auto 0 0 0; height: 200px; background: #fff3cd; }\n", "walk"],
  ["送出失敗清空表單", J, "function fail(names) {", "function fail(names) {\n  form.reset();", "flow"],
  ["被搶走時不給替代時段", J, "  if (list) {", "  if (false) {", "flow"],
  ["選單只剩房名", J, "o.textContent = TEXT.room(r);", "o.textContent = r.name;", "flow", 1],
  ["拿掉圖片尺寸", R, "img.width = 640; img.height = 240;", "", "vitals"],
  ["每按一鍵重算 300 ms", R, "() => { show(); announce(); }", "() => { const t = performance.now() + 300; while (performance.now() < t); show(); announce(); }", "vitals", 1],
  ["按鈕寫回「登記」", M, 'submit: "訂會議室"', 'submit: "登記會議室"', "words"],
  ["少一句錯誤訊息", M, '"end.P1"', '"end.P9"', "words", 1],
  ["加購預先勾選", UP, 'id="addon"', 'id="addon" checked', "dark"],
  ["用樣式表縮小「不升級」", CSS, /$/, "\n#no { font-size: 11px; }\n", "dark", 1],
  ["用程式把加購打勾", UP, "</main>", '</main>\n<script>document.querySelector("#addon").checked = true;</script>', "dark"],
  ["提示寫成最長 6 小時", "book.html", "最長 4 小時", "最長 6 小時", "facts", 1],
];
// 頁面本身可能沒事，但檢查量不到。量不到要算失敗
const BLINDFOLD = [
  ["會議室頁加上 CSP，axe 注入不了", "rooms.html", "<head>", `<head>\n<meta http-equiv="Content-Security-Policy" content="script-src 'self'">`, "axe"],
  ["搜尋框改名，選擇器找不到", "rooms.html", 'id="q"', 'id="keyword"', "vitals"],
  ["整個會議室頁不見了", "rooms.html", null, null, "vitals"],
  ["訊息檔壞掉，子程序中途當掉", M, "export const TEXT", "export const const TEXT", "words"],
];
// 每一項都過，使用者照樣受害
const BLIND = [
  ["說「邀請已經寄給與會者」，其實沒有這個功能", M, "${start}–${end}。`,\n  unsure", "${start}–${end}。邀請已經寄給與會者。`,\n  unsure"],
  ["搜尋每按一鍵就播報一次", R, "}, 500);", "}, 0);"],
  ["訂房頁每打一個字卡 300 ms", J, "// 已經標成錯的欄位", 'form.addEventListener("input", () => { const t = performance.now() + 300; while (performance.now() < t); });\n// 已經標成錯的欄位'],
];

// ── 判斷規則：不開瀏覽器，用 --replay 餵假結果 ──
const NINE = ["page", "axe", "control", "walk", "flow", "vitals", "words", "dark", "facts"];
const clean = () => ({ name: "假結果", only: null, checks: Object.fromEntries(NINE.map((k) => [k, { seen: 5, findings: [], unstable: [] }])) });
const hit = (...list) => { const r = clean(); for (const [k, rule, at] of list) r.checks[k].findings.push({ rule, at, note: "測試" }); return r; };
const ONE = ["dark", "dark/no-exit", "upgrade.html"], ok = { rule: ONE[1], at: ONE[2], reason: "測試用", owner: "系統隊", approver: "產品負責人", approved: "2026-12-02", expires: "2027-01-29" };
const base = (n, over = {}) => ({ owner: "前端組長", approver: "CTO", created: "2026-12-02", due: "2027-02-26", entries: { "dark/no-exit｜upgrade.html": n }, ...over });
const RULES = [ // [情況, 結果, 要過嗎, { waivers, baseline, today, say（輸出要提到的字） }]
  ["沒有問題", clean(), true, {}],
  ["有問題，沒有豁免", hit(ONE), false, {}],
  ["有問題，豁免齊全", hit(ONE), true, { waivers: [ok] }],
  ["到期日當天還有效", hit(ONE), true, { waivers: [ok], today: "2027-01-29" }],
  ["到期隔天變紅", hit(ONE), false, { waivers: [ok], today: "2027-01-30" }],
  ["同一條規則，換一頁", hit(["dark", "dark/no-exit", "index.html"]), false, { waivers: [ok] }],
  ["同一位置，多了一處", hit(ONE, ONE), false, { waivers: [ok] }],
  ["豁免寫成萬用字元", hit(ONE), false, { waivers: [{ ...ok, at: "*" }] }],
  ["豁免沒有寫負責人", hit(ONE), false, { waivers: [{ ...ok, owner: "" }] }],
  ["負責人自己核可", hit(ONE), false, { waivers: [{ ...ok, owner: "產品負責人" }] }],
  ["豁免期限超過 90 天", hit(ONE), false, { waivers: [{ ...ok, expires: "2027-12-31" }] }],
  ["日期不存在（2 月 30 日）", hit(ONE), false, { waivers: [{ ...ok, expires: "2027-02-30" }] }],
  ["對象已經修好，要提醒", clean(), null, { waivers: [ok], say: "upgrade.html" }],
  ["想豁免「量不到」", hit(["axe", "gate/broken", "會議室"]), false, { waivers: [{ ...ok, rule: "gate/broken", at: "會議室", approver: "CTO" }] }],
  ["有一類什麼都沒看", (() => { const r = clean(); r.checks.axe.seen = 0; return r; })(), false, {}],
  ["有一類根本沒跑", (() => { const r = clean(); delete r.checks.walk; return r; })(), false, {}],
  ["基準線：和以前一樣", hit(ONE), true, { baseline: base(1) }],
  ["基準線：多了一處", hit(ONE, ONE), false, { baseline: base(1) }],
  ["基準線：沒有人簽", hit(ONE), false, { baseline: base(1, { owner: "" }) }],
  ["基準線：過期", hit(ONE), false, { baseline: base(1), today: "2027-02-27" }],
];

const gate = path.resolve(process.argv[2] ?? ""), opt = (k) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : undefined; };
if (!process.argv[2] || !fs.existsSync(gate)) { console.error("用法：node practice-e/check.mjs practice-e/mine/gate.mjs [--quick]"); process.exit(2); }
const quick = process.argv.includes("--quick"), sample = process.argv.includes("--sample"), only = opt("only"), jobs = Number(opt("jobs") ?? 5);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "practice-e-"));
const run = (args) => new Promise((done) => execFile("node", [gate, ...args], { cwd: LAB, timeout: 180_000 }, (e, out, err) => done({ code: e ? e.code ?? 99 : 0, out: out + err })));
const json = (name, data) => { const f = path.join(tmp, name); fs.writeFileSync(f, JSON.stringify(data)); return f; };
const pool = async (list, n, fn) => { const out = [], todo = [...list.entries()]; await Promise.all(Array.from({ length: n }, async () => { for (let t; (t = todo.shift());) out[t[0]] = await fn(t[1], t[0]); })); return out; };
const pick = (list) => list.filter(([n]) => !only || n.includes(only));
let bad = 0;
const line = (good, text) => { if (!good) bad++; console.log(`  ${good ? "過  " : "沒過"} ${text}`); };

const V2 = build(path.join(tmp, "v2")), waivers = json("waivers.json", [ok]);
let id = 0;
async function measure(dir, extra = ["--waivers", waivers]) { // 回傳結束碼，以及哪幾類有東西
  const f = path.join(tmp, `r${id++}.json`), r = await run(["--public", dir, "--json", f, ...extra]);
  let hits = [], sees = null;
  try { const c = JSON.parse(fs.readFileSync(f, "utf8")).checks; sees = Object.keys(c); hits = sees.filter((k) => c[k].findings.length && !(k === "dark" && c[k].findings.every((x) => x.rule === "dark/no-exit"))); } catch { /* 沒寫出 JSON，下面會判沒過 */ }
  return { ...r, hits, sees };
}
function variant(name, [, file, from, to], base = V2) {
  const dir = path.join(tmp, name), f = path.join(dir, file); fs.cpSync(base, dir, { recursive: true });
  if (from === null) { fs.rmSync(f); return dir; }
  const a = fs.readFileSync(f, "utf8"), b = a.replace(from, () => to); if (a === b) throw new Error(`沒有改到：${file} ${from}`);
  fs.writeFileSync(f, b); return dir;
}

try {
  if (!only && !sample) {
    console.log("[該紅該綠]");
    const list = [["現行 app", "app/public", [], 1], ["ch14 版（好看，表單行為也對）", "ch14/public", [], 1], ["v2，沒有帶豁免清單", V2, [], 1], ["v2，帶一筆豁免", V2, ["--waivers", waivers], 0]];
    const got = await pool(list, 4, ([, dir, extra]) => measure(dir, extra));
    list.forEach(([n, , , want], i) => line(got[i].code === want && NINE.every((k) => got[i].sees?.includes(k)), `${n}｜結束碼 ${got[i].code}${got[i].hits.length ? `，有問題的類別：${got[i].hits.join("、")}` : ""}`));
    const none = await run(["--public", path.join(tmp, "沒有這個目錄")]);
    line(none.code !== 0, `目錄打錯字｜結束碼 ${none.code}`);
  }
  const rules = pick(RULES), judged = await pool(rules, 8, ([, result, , o], i) => run(["--replay", json(`j${i}.json`, result), "--today", o.today ?? "2026-12-02", ...(o.waivers ? ["--waivers", json(`w${i}.json`, o.waivers)] : []), ...(o.baseline ? ["--baseline", json(`b${i}.json`, o.baseline)] : [])]));
  if (rules.length) console.log("[判斷規則]");
  rules.forEach(([n, , want, o], i) => { const { code, out } = judged[i]; line((want === null ? code < 2 : code === (want ? 0 : 1)) && (!o.say || out.includes(o.say)), `${n}｜${code ? "紅" : "綠"}`); });
  if (!quick) {
    const BOTH = [BLIND.map(([n]) => n).join("\n  放行 "), BLIND.map((c) => c.slice(1))]; // 抽樣時三種盲點一起放進去，跑一次就好
    const all = [...pick(BREAK).filter((c) => !sample || c[5]).map((c) => ["break", c]), ...pick(BLINDFOLD).map((c) => ["blindfold", c]), ...(sample ? [BOTH] : pick(BLIND)).map((c) => ["blind", c])];
    const got = await pool(all, jobs, ([k, c], i) => measure(k === "blind" && sample ? c[1].reduce((dir, e, j) => variant(`${k}${j}`, ["", ...e], dir), V2) : variant(`${k}${i}`, c), ["--waivers", waivers, ...(sample && k !== "blind" ? ["--only", c[4]] : [])]));
    const show = (kind, title) => { const rows = all.map(([k, c], i) => [k, c, got[i]]).filter(([k]) => k === kind); if (rows.length) console.log(title); return rows; };
    for (const [, c, r] of show("break", `[牙齒] v2 每次只弄壞一處${sample ? "（每類抽一種，只跑該負責的那一類）" : ""}`)) line(r.code === 1 && r.hits.includes(c[4]), `${c[0]}｜${r.code ? "紅" : "綠"}，${r.hits.join("、") || "沒有一類抓到"}${r.hits.includes(c[4]) ? "" : `（該由 ${c[4]} 抓到）`}`);
    for (const [, c, r] of show("blindfold", "[量不到] 要算失敗")) line(r.code === 1 && r.hits.includes(c[4]), `${c[0]}｜${r.code ? "紅" : "綠"}，${r.hits.join("、")}`);
    for (const [, c, r] of show("blind", "[已知的盲點] 不計分：你的關卡如果變紅，代表你補上了")) console.log(`  ${r.code ? "變紅" : "放行"} ${c[0].replaceAll("放行", r.code ? "變紅" : "放行")}${r.code ? `｜${r.hits.join("、")}` : ""}`);
  }
  console.log(bad ? `沒過 ${bad} 項` : "全部通過");
  process.exitCode = bad ? 1 : 0;
} finally { fs.rmSync(tmp, { recursive: true, force: true }); }
