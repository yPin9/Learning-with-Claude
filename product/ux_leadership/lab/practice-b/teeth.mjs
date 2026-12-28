// 檢查有沒有牙齒：把參考解答複製到暫存目錄，每次只弄壞一處，看對應的那一項會不會變紅。最後列出看不出來的錯。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { live, runDocs, runLive, reuse } from "./check.mjs";

const SOL = path.join(import.meta.dirname, "solution");
const J = "public/book.js", S = "public/slots.js", M = "public/messages.js";
// [弄壞什麼, 檔案, 原文, 改成, 該變紅的檢查]
const CASES = [
  ["選單只剩房名", J, "o.textContent = TEXT.room(r);", "o.textContent = r.name;", "UX-09"],
  ["送出後才檢查占用", J, "if (WHEN.includes(e.target.name)) precheck();", "", "送出前就看到"],
  ["抄本的關門時間寫成 21:00", S, "> 1200", "> 1260", "每一個時段都訂得到"],
  ["替代時段也做成主要按鈕", J, 'b.className = "btn"', 'b.className = "btn primary"', "UX-08"],
  ["選了之後整張表單清空", J, "  set({ ...s, date });", "  form.reset();\n  set({ ...s, date });", "選了替代時段再訂下"],
  ["選了之後焦點掉了", J, "  submit.focus(); //", "  //", "選了替代時段再訂下"],
  ["被搶走時不給替代時段", J, "  if (list) {", "  if (false) {", "送出瞬間被搶走"],
  ["被搶走時焦點不動", J, "return slots.focus(); //", "return; //", "送出瞬間被搶走"],
  ["每一間都滿時不說", M, "，每一間都沒有空檔放得下 ${len}。請換一天", "，請再試試看", "每一間都滿"],
  ["不管答案是不是過期的", J, "if (id !== asking) return;", "", "先問的答案晚到"],
  ["查不到時不說", J, "if (!r) return note(TEXT.noCheck);", "if (!r) return;", "查不到占用"],
  ["自己訂的也說別人訂走", J, "ownBooking(data).catch(() => null)", "null", "回應遺失"],
  ["替代時段用 <div> 做", J, "function button(text, onClick) {\n  const b = document.createElement(\"button\");", "function button(text, onClick) {\n  const b = document.createElement(\"div\");", "只用鍵盤"],
  ["流程圖少畫一個出口", "flow.json", '{ "點一個替代時段": "可以送出", "每一間都滿": "當天沒有空檔" }', "{}", "死路"],
  ["改了畫面沒改對照表", M, "剛剛被別人訂走了，你還沒訂到。", "晚了一步，你還沒訂到。", "每個錯誤狀態"],
  ["送出失敗清空表單", J, "function fail(names) {", "function fail(names) {\n  form.reset();", "Ch 12"],
  ["少一句錯誤訊息", M, '"end.P1"', '"end.P9"', "Ch 13 的錯誤"],
];
// 每一項檢查都會過，使用者卻會受害
const BLIND = [
  ["空的時段說成「已經幫你保留了」", M, "目前是空的。", "已經幫你保留了。"],
  ["12 人的會，先推薦 4 人的房間", S, "(b.capacity >= size) - (a.capacity >= size) || Math.abs(a.capacity - size) - Math.abs(b.capacity - size)", "a.capacity - b.capacity"],
  ["流程圖寫了產品沒做的出口", "flow.json", '"到「我的預約」確認": "我的預約", "直接再按', '"系統自動重送": "訂到了", "直接再按'],
];

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "practice-b-"));
function broken(i, [, file, from, to]) {
  const dir = path.join(tmp, String(i));
  fs.cpSync(SOL, dir, { recursive: true });
  const text = fs.readFileSync(path.join(dir, file), "utf8");
  if (!text.includes(from)) throw new Error(`找不到要改的字：${from}`);
  fs.writeFileSync(path.join(dir, file), text.replace(from, () => to));
  return dir;
}
const browser = await chromium.launch();
try {
  const all = await Promise.all([
    ...CASES.map(async (c, i) => {
      const dir = broken(i, c), hit = (rows) => rows.find(([n]) => n.includes(c[4]));
      const rows = Object.keys(live).some((n) => n.includes(c[4])) ? (await runLive(browser, dir, { only: [c[4]], jobs: 1 })).rows : [...runDocs(dir), ...(c[4].startsWith("Ch") ? await reuse(dir) : [])];
      const [, ok, note] = hit(rows); return [c[0], ok, note];
    }),
    ...BLIND.map(async (c, i) => {
      const dir = broken(`b${i}`, c), rows = [...runDocs(dir), ...(await runLive(browser, dir, { jobs: 3 })).rows, ...await reuse(dir)];
      const bad = rows.filter(([, ok]) => !ok); return [c[0], !bad.length, bad.map(([n, , note]) => `${n}：${note}`).join("；")];
    }),
  ]);
  const cases = all.slice(0, CASES.length), missed = cases.filter(([, ok]) => ok).length;
  for (const [n, ok, note] of cases) console.log(`  ${ok ? "沒抓到" : "變紅"}  ${n}｜${note.slice(0, 52)}`);
  console.log(`  ${cases.length} 種弄壞的方式，漏掉 ${missed} 種`);
  console.log("[已知的盲點] 每一項都過，使用者卻會受害");
  for (const [n, ok, note] of all.slice(CASES.length)) console.log(`  ${ok ? "照樣 PASS" : `變紅 ${note}`}  ${n}`);
  process.exitCode = missed ? 1 : 0;
} finally {
  await browser.close();
  fs.rmSync(tmp, { recursive: true, force: true });
}
