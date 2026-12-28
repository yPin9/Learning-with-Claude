// 起點：參數、JSON 與結束碼已經接好；判斷規則還是空的，所以它現在幾乎什麼都放行。
// 用法：node practice-e/mine/gate.mjs --public DIR [--waivers FILE] [--baseline FILE] [--today YYYY-MM-DD] [--json FILE] [--only words,facts]
//       node practice-e/mine/gate.mjs --replay FILE ...   不重新量，拿 --json 存下來的結果重新判斷
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";
import { NOW } from "../../app/server.mjs";
import { CHECKS } from "./checks.mjs";

// result ＝ { name, only, checks: { 類別: { seen, findings, unstable } } }
export function judge(result, { waivers, baseline, today }) {
  const blocked = Object.values(result.checks).flatMap((c) => c.findings);
  // TODO：九類都跑了嗎？每一類都真的有看到東西嗎？
  // TODO：豁免（rule＋at 完全相同、欄位齊全、沒過期、不超過 max）
  // TODO：基準線（同一個 rule＋at 不能比以前多；沒有人簽、過期都不算數）
  return { pass: blocked.length === 0, blocked, notes: [] };
}

function report(result, v, today) {
  // TODO：寫成 PO 讀得懂的樣子：能不能上線、誰會怎樣、哪些是暫時放行的、到哪一天
  return [`${v.pass ? "PASS" : "FAIL"}｜${result.name}｜今天 ${today}`, ...v.blocked.map((f) => `  ${f.rule}｜${f.at}｜${f.note}`)].join("\n");
}

const arg = (k) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : undefined; };
const load = (f, d) => (f ? JSON.parse(fs.readFileSync(f, "utf8")) : d);
const today = arg("today") ?? NOW.slice(0, 10), dir = arg("public"), only = arg("only")?.split(",") ?? null;
let result = load(arg("replay"), null);
if (!result) {
  if (!dir || !fs.existsSync(dir)) { console.error("用法：--public 目錄"); process.exit(2); }
  const browser = await chromium.launch(), ctx = { dir: path.resolve(dir), browser }, checks = {};
  for (const [k, fn] of Object.entries(CHECKS)) if (!only || only.includes(k)) checks[k] = await fn(ctx); // TODO：其中一類丟例外或卡住時，會發生什麼事？
  await browser.close();
  result = { name: dir, only, checks };
}
if (arg("json")) fs.writeFileSync(arg("json"), JSON.stringify(result));
const v = judge(result, { waivers: load(arg("waivers"), []), baseline: load(arg("baseline"), null), today });
process.stdout.write(`${report(result, v, today)}\n`, () => process.exit(v.pass ? 0 : 1));
