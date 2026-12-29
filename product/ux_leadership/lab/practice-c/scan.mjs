// 機器找得到幾條？現成工具與本課自己寫的檢查各跑一遍，數它們指到答案表裡的哪幾條。
// 用法：node practice-c/scan.mjs [--reveal]　預設只印條數，--reveal 才印編號。
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { STATES, visit, axe, suspects } from "../ch32/lib.mjs";
import { measure } from "../ch30/measure.mjs";
import { lint } from "../ch20/lint.mjs";
import { strings, check } from "../ch13/lint_words.mjs";
import fs from "node:fs";

const APP = "app/public", reveal = process.argv.includes("--reveal"), browser = await chromium.launch();
async function pages() { // 五頁加三個要操作才會出現的狀態
  const srv = await start({ publicDir: path.resolve(APP), latency: 0 }), page = await browser.newPage(), n = { fake: 0, nolabel: 0 };
  for (const name of Object.keys(STATES)) {
    await visit(page, srv.url, name);
    for (const v of await axe(page)) n[v.id] = (n[v.id] ?? 0) + v.n;
    if (!name.includes("：")) { const s = await suspects(page); n.fake += s.fake; if (name === "訂房") n.nolabel = s.nolabel; }
  }
  await page.close(); await srv.close();
  return n;
}
const [n, v, dark] = await Promise.all([pages(), measure(browser, APP, { keys: "o" }), lint([APP], true)]);
await browser.close();
const words = fs.readdirSync(APP).filter((f) => /\.(html|js)$/.test(f)).flatMap((f) => strings(path.join(APP, f)).flatMap(([, s]) => check(s).map(([w]) => w)));
const darks = [...dark.values()].flat().filter((x) => x.level === "error").length, has = (...w) => words.filter((x) => w.includes(x)).length;

// 每一列：工具、報出什麼、[答案編號, 這次真的有報出來嗎]。工具沒報就不算，不靠記憶填表。
const groups = {
  "現成工具": [
    ["axe（WCAG A、AA）", `對比 ${n["color-contrast"]} 處、按鈕太小 ${n["target-size"]} 處、圖片沒有替代文字 ${n["image-alt"]} 處`, [["UX-11", n["color-contrast"]]]],
    ["web-vitals", `CLS ${v.cls > 0.1 ? "超過" : "低於"} 0.1、INP ${v.inp > 200 ? "超過" : "低於"} 200 ms`, [["UX-13", v.cls > 0.1], ["UX-14", v.inp > 200]]],
  ],
  "本課自己寫的檢查": [
    ["鍵盤停不到的假控制項", `${n.fake} 個`, [["UX-12", n.fake]]],
    ["訂房頁沒有 <label> 的欄位", `${n.nolabel} 個`, [["UX-06", n.nolabel]]],
    ["黑暗模式 lint", `${darks} 個 error`, [["UX-15", darks]]],
    ["用詞表", `${words.length} 處`, [["UX-01", has("作業", "檢索")], ["UX-16", has("登記", "申請", "單據")], ["UX-03", has("代碼")]]],
  ],
};
const found = new Set();
for (const [g, list] of Object.entries(groups)) {
  console.log(`[${g}]`);
  for (const [tool, what, ids] of list) {
    const hit = ids.filter(([, ok]) => ok).map(([i]) => i);
    hit.forEach((i) => found.add(i));
    console.log(`  ${tool}：${what} → 清單裡的 ${hit.length} 條${reveal ? `（${hit.join("、")}）` : ""}`);
  }
  console.log(`  累計 ${found.size}/18`);
}
const all = Array.from({ length: 18 }, (_, i) => `UX-${String(i + 1).padStart(2, "0")}`), left = all.filter((i) => !found.has(i));
console.log(`[兩種都沒報] ${left.length} 條${reveal ? `：${left.join("、")}` : "，只能靠人走一遍"}`);
