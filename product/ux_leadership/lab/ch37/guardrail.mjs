// 設計系統當護欄：Ch 28 的元件擋得住什麼、擋不住什麼。用法：node ch37/guardrail.mjs
import { button, field } from "../ch28/components.mjs";

const attempts = [
  ["欄位沒有 label", () => field({ id: "date", hint: "YYYY-MM-DD" })],
  ["自創一種按鈕", () => button({ label: "訂會議室", kind: "gradient" })],
  ["提示寫錯上限", () => field({ id: "end", label: "結束時間", hint: "最長 6 小時" })],
  ["兩個主要按鈕", () => button({ label: "清空表單", kind: "primary" }) + button({ label: "訂會議室", kind: "primary" })],
];
for (const [what, make] of attempts) {
  let r = "產出來了";
  try { make(); } catch (e) { r = `擋下：${e.message}`; }
  console.log(`  ${what}｜${r}`);
}
