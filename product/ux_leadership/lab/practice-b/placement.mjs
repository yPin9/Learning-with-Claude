// 替代時段放在「訂會議室」按鈕上面還是下面？同一份解答，只換位置，量按鈕有沒有被推走、鍵盤要按幾下。
// 順便核對前端抄本 localRule() 和後端 validate() 有沒有各說各話。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start, validate, NOW } from "../app/server.mjs";
import { localRule } from "./solution/public/slots.js";

const SOL = path.join(import.meta.dirname, "solution/public"), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "practice-b-"));
fs.cpSync(SOL, tmp, { recursive: true });
const html = fs.readFileSync(path.join(tmp, "book.html"), "utf8"), panel = html.match(/<div class="msg" id="msg".*\n<div id="slots".*\n/)[0];
fs.writeFileSync(path.join(tmp, "book.html"), html.replace(panel, "").replace('<div class="actions">', panel + '<div class="actions">'));

const browser = await chromium.launch();
for (const [name, dir] of [["按鈕上面", tmp], ["按鈕下面", SOL]]) {
  const srv = await start({ publicDir: dir }), page = await browser.newPage({ viewport: { width: 1000, height: 900 } });
  await page.goto(srv.url + "/book.html", { waitUntil: "networkidle" });
  await page.selectOption("#room", "tokyo");
  for (const [k, v] of [["title", "提案"], ["date", "12/3"], ["start", "14:00"], ["end", "15:00"]]) await page.fill(`#${k}`, v);
  const y = () => page.evaluate(() => Math.round(document.querySelector("#submit").getBoundingClientRect().y)), before = await y();
  await page.keyboard.press("Tab"); await page.waitForSelector("#slots button");
  const at = await page.evaluate(() => document.activeElement.id), moved = await y() - before;
  let n = 0; while (n < 30 && !(await page.evaluate(() => document.activeElement.closest("#slots button")))) { await page.keyboard.press("Tab"); n++; }
  console.log(`  放在${name}：按鈕被推動 ${moved} px；離開最後一欄時焦點在 #${at}，再按 ${n} 次 Tab 到第一個選項`);
  await page.close(); await srv.close();
}
await browser.close();
fs.rmSync(tmp, { recursive: true, force: true });

const T = Array.from({ length: 96 }, (_, i) => `${String(Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`);
let n = 0, diff = 0;
for (const date of ["2026-12-01", "2026-12-02", "2026-12-07"]) for (const a of T) for (const b of T) {
  const c = { room: "tokyo", title: "x", date, start: a, end: b }, x = localRule(c, NOW), y = validate(c, [])?.body;
  n++; if (x?.rule !== y?.rule || x?.field !== y?.field) diff++;
}
console.log(`  前端抄本對後端規則：${n} 種時間組合，結論不同 ${diff} 種`);
process.exitCode = diff ? 1 : 0;
