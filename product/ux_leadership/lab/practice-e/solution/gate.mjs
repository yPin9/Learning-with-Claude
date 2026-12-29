// 體驗品質關卡。用法：
//   node practice-e/solution/gate.mjs --public DIR [--waivers FILE] [--baseline FILE] [--today YYYY-MM-DD]
//     --only words,facts   只跑幾類（結論會標成「部分檢查」）
//     --json FILE          把量到的結果存成 JSON；--replay FILE 不重新量，拿存檔重新判斷
//     --init FILE          把現況存成基準線（簽名與期限留白，要人填）；--tighten 把修好的從基準線刪掉
// 結束碼：0 可以合併、1 擋下、2 用法錯誤
import fs from "node:fs";
import path from "node:path";
import { NOW } from "../../app/server.mjs";
import { NAMES, needsBrowser, runChecks } from "./checks.mjs";

export const LONGEST = 90; // 豁免與基準線最長 90 天（作者的選擇：一季要重新簽一次）
export const APPROVER = (rule) => (/^(dark|facts)\//.test(rule) ? "產品負責人" : "CTO"); // 會動到錢與承諾的由產品負責人簽
const DAY = 864e5, days = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / DAY);
const isDate = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s ?? "") && !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().startsWith(s);
const keyOf = (f) => `${f.rule}｜${f.at}`;

function count(result) { // 同一種問題在同一個位置出現幾次
  const m = new Map();
  for (const c of Object.values(result.checks)) for (const f of c.findings) { const k = keyOf(f), x = m.get(k) ?? { ...f, n: 0 }; x.n++; m.set(k, x); }
  return m;
}

// 豁免清單自己也要合格。寫錯的豁免等於沒有，而且會讓關卡變紅，不會默默失效
export function vetWaivers(list, today) {
  const errors = [], good = [], expired = [];
  if (!Array.isArray(list)) return { errors: ["豁免清單要是一個陣列"], good, expired };
  for (const w of list) {
    const name = `${w.rule}｜${w.at}`, no = (t) => errors.push(`${name}：${t}`), n0 = errors.length;
    for (const k of ["rule", "at", "reason", "owner", "approver", "approved", "expires"]) if (!String(w[k] ?? "").trim()) no(`沒有寫 ${k}`);
    if (/[*]/.test(`${w.rule}${w.at}`)) no("不能用萬用字元，一筆只能豁免一個位置");
    if (/^gate\//.test(w.rule)) no("量不到不能豁免，請修檢查");
    if (!(Number.isInteger(w.max ?? 1) && (w.max ?? 1) > 0)) no("max 要是正整數");
    if (!isDate(w.approved) || !isDate(w.expires)) no("日期要寫成 YYYY-MM-DD");
    else if (days(w.approved, w.expires) > LONGEST) no(`期限超過 ${LONGEST} 天`);
    else if (w.approved > today) no("核可日期在未來");
    if (w.approver && w.approver !== APPROVER(w.rule)) no(`這一類要由${APPROVER(w.rule)}核可`);
    if (w.owner && w.owner === w.approver) no("負責人不能自己核可");
    if (errors.length === n0) (w.expires < today ? expired : good).push(w); // 到期日當天還有效
  }
  return { errors, good, expired };
}

// 純函式：量到的結果＋豁免＋基準線＋今天 → 結論。不碰瀏覽器，所以可以用假資料一毫秒測一次
export function judge(result, { waivers = [], baseline = null, today }) {
  const found = count(result), blocked = [], notes = [], broken = [];
  const ran = new Set(Object.keys(result.checks));
  if (!result.only) for (const k of Object.keys(NAMES)) if (!ran.has(k)) broken.push(`${NAMES[k][0]}：沒有跑`);
  for (const [k, c] of Object.entries(result.checks)) {
    if (!(c.seen > 0) && !c.findings.some((f) => f.rule === "gate/broken")) broken.push(`${NAMES[k]?.[0] ?? k}：什麼都沒看到，不能當成通過`);
    for (const u of c.unstable ?? []) notes.push(`${NAMES[k][0]}｜${u}`);
  }
  const { errors, good, expired } = vetWaivers(waivers, today);
  for (const e of errors) broken.push(`豁免寫得不完整｜${e}`);
  for (const w of expired) notes.push(`豁免已過期（${w.expires}），不再有效｜${w.rule}｜${w.at}，負責人 ${w.owner}`);
  let old = {};
  if (baseline) {
    const lack = ["owner", "approver", "due"].filter((k) => !baseline[k]);
    if (lack.length || !isDate(baseline.due)) broken.push(`基準線還沒有人簽：缺 ${lack.join("、") || "正確的 due"}`);
    else if (days(baseline.created, baseline.due) > LONGEST) broken.push(`基準線的期限超過 ${LONGEST} 天`);
    else if (baseline.due < today) notes.push(`基準線已過期（${baseline.due}），不再有效，負責人 ${baseline.owner}`);
    else old = baseline.entries;
  }
  const used = new Set(), keptBy = {}; let kept = 0;
  for (const [k, f] of found) {
    if (f.rule.startsWith("gate/")) { broken.push(`${f.at}｜${f.note}`); continue; }
    const w = good.find((x) => keyOf(x) === k), a = Math.min(f.n, old[k] ?? 0), b = Math.min(f.n - a, w ? w.max ?? 1 : 0);
    kept += a;
    const c = f.rule.split("/")[0]; keptBy[c] = (keptBy[c] ?? 0) + a;
    if (w) used.add(w);
    if (f.n > a + b) blocked.push({ ...f, n: f.n - a - b });
  }
  blocked.sort((a, b) => (keyOf(a) < keyOf(b) ? -1 : 1)); // 檢查是同時跑的，完成的順序每次不同
  const here = (rule) => ran.has(rule.split("/")[0]);
  for (const w of good) {
    if (!used.has(w) && here(w.rule)) notes.push(`豁免的對象已經不在，請刪掉｜${w.rule}｜${w.at}`);
    else if (days(today, w.expires) <= 14) notes.push(`豁免剩 ${days(today, w.expires)} 天｜${w.rule}｜${w.at}，負責人 ${w.owner}`);
  }
  const fixed = Object.keys(old).filter((k) => here(k) && (found.get(k)?.n ?? 0) < old[k]).length;
  if (fixed) notes.push(`基準線裡有 ${fixed} 項變好了，請用 --tighten 收緊，免得又退回去`);
  return { pass: !blocked.length && !broken.length, blocked, broken, notes, kept, keptBy, waived: [...used] };
}

function report(result, v, today, fixedDay, full) {
  const say = [], name = result.name, group = (k) => v.blocked.filter((f) => f.rule.startsWith(`${k}/`));
  say.push(`體驗品質關卡｜${name}｜今天 ${today}${fixedDay ? "（案例日期，不是電腦的日期）" : ""}`);
  const red = Object.keys(result.checks).filter((k) => group(k).length), part = result.only ? "（部分檢查，不能當成合併的依據）" : "";
  say.push(v.pass ? `PASS：${v.kept ? `沒有比基準線更糟，還有 ${v.kept} 處舊問題` : `${Object.keys(result.checks).length} 類檢查都過`}${v.waived.length ? `，其中 ${v.waived.length} 項是暫時豁免` : ""}${part}` : `FAIL：${[red.length && `${red.length} 類檢查沒過`, v.broken.length && `${v.broken.length} 件事沒辦法確認`].filter(Boolean).join("，")}${part}`);
  for (const [k, c] of Object.entries(result.checks)) {
    const bad = group(k), n = bad.reduce((s, f) => s + f.n, 0);
    const waived = v.waived.filter((w) => w.rule.startsWith(`${k}/`)).length, but = [v.keptBy[k] && `${v.keptBy[k]} 處，沒有變多`, waived && `${waived} 項豁免`].filter(Boolean).join("、"); // 放行的也要寫出來，不能只寫「過」
    if (!bad.length) { say.push(`  ${c.seen && !c.findings.some((f) => f.rule.startsWith("gate/")) ? (v.keptBy[k] ? "舊帳" : "過  ") : "不明"} ${NAMES[k][0]}${but && `（${but}）`}`); continue; }
    say.push(`  擋下 ${NAMES[k][0]}：${n} 處｜${NAMES[k][1]}`);
    for (const f of full ? bad : bad.slice(0, 3)) say.push(`         ${f.rule}｜${f.at}${f.n > 1 ? `（${f.n} 處）` : ""}｜${f.note}`);
    if (!full && bad.length > 3) say.push(`         還有 ${bad.length - 3} 項，加 --full 全部列出`);
  }
  for (const b of v.broken) say.push(`  沒辦法確認｜${b}`);
  if (v.kept && !v.pass) say.push(`  基準線｜另外 ${v.kept} 處舊問題先不擋`);
  for (const w of v.waived) say.push(`  豁免｜${w.rule}｜${w.at}｜到 ${w.expires}，負責人 ${w.owner}，${w.approver}核可｜${w.reason}`);
  for (const n of v.notes) say.push(`  提醒｜${n}`);
  say.push("  這道關卡不看：說的功能是不是真的有、該不該做、報讀軟體唸起來順不順");
  return say.join("\n");
}

if (import.meta.main) {
  const arg = (k) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : undefined; }, flag = (k) => process.argv.includes(`--${k}`);
  const quit = (code, text) => process.stdout.write(`${text}\n`, () => process.exit(code)); // 等字印完才結束，順便收掉還開著的伺服器
  const load = (f, d) => (f ? JSON.parse(fs.readFileSync(f, "utf8")) : d);
  const today = arg("today") ?? NOW.slice(0, 10), only = arg("only")?.split(","), dir = arg("public"), replay = arg("replay");
  if (!isDate(today) || only?.some((k) => !NAMES[k]) || (!replay && !(dir && fs.existsSync(dir) && fs.statSync(dir).isDirectory()))) quit(2, "用法：node gate.mjs --public 目錄 [--waivers 檔] [--baseline 檔] [--today YYYY-MM-DD] [--only 代號,代號]");
  else try {
    const waivers = load(arg("waivers"), []), file = arg("baseline"), baseline = load(file, null); // 先讀設定，壞了就不必等瀏覽器
    let result;
    if (replay) result = load(replay);
    else {
      const browser = needsBrowser(only) ? await (await import("playwright")).chromium.launch() : null;
      const near = path.relative(process.cwd(), path.resolve(dir));
      result = { name: near.startsWith("..") ? path.basename(dir) : near, only: only ?? null, checks: await runChecks(dir, browser, only) };
      await browser?.close();
    }
    if (arg("json")) fs.writeFileSync(arg("json"), JSON.stringify(result, null, 1));
    const v = judge(result, { waivers, baseline, today });
    if (arg("init")) {
      const list = [...count(result)].filter(([, f]) => !f.rule.startsWith("gate/")).sort(([a], [b]) => (a < b ? -1 : 1));
      fs.writeFileSync(arg("init"), JSON.stringify({ owner: "", approver: "", created: today, due: "", entries: Object.fromEntries(list.map(([k, f]) => [k, f.n])) }, null, 1), { flag: "wx" }); // wx：不准蓋掉已經有的基準線
      quit(0, `存了 ${list.length} 項、${list.reduce((s, [, f]) => s + f.n, 0)} 處。owner、approver、due 是空的，填好才會生效`);
    } else if (flag("tighten") && baseline) {
      const now = count(result), was = Object.entries(baseline.entries), left = was.map(([k, n]) => [k, result.checks[k.split("/")[0]] ? Math.min(n, now.get(k)?.n ?? 0) : n]).filter(([, n]) => n);
      fs.writeFileSync(file, JSON.stringify({ ...baseline, entries: Object.fromEntries(left) }, null, 1)); // 只會變少，新問題加不進來
      const sum = (x) => x.reduce((s, [, n]) => s + n, 0);
      quit(0, `基準線從 ${sum(was)} 處收緊到 ${sum(left)} 處`);
    } else quit(v.pass ? 0 : 1, report(result, v, today, !arg("today"), flag("full")));
  } catch (e) { quit(1, `FAIL：關卡自己壞了，不能當成通過｜${e.message.split("\n")[0]}`); }
}
