// 對比計算器。node ch14/contrast.mjs '#aaa' '#fff' 算一組；不給參數就算預約系統改前與改後用到的顏色。
import { rgb, linear, luminance, ratio, show } from "./color.mjs";

const [fg, bg = "#fff"] = process.argv.slice(2);
if (fg) {
  for (const c of [fg, bg]) {
    const v = rgb(c);
    console.log(`${c}  0–255：${v.join(" ")}  線性：${v.map((x) => linear(x).toFixed(4)).join(" ")}  相對亮度 L＝${luminance(c).toFixed(4)}`);
  }
  const r = ratio(fg, bg);
  console.log(`對比＝(亮＋0.05)÷(暗＋0.05)＝${show(r)}:1　一般文字 4.5 ${r >= 4.5 ? "過" : "沒過"}、大字與元件外框 3 ${r >= 3 ? "過" : "沒過"}`);
} else {
  const rows = [
    ["狀態文字「已預約」", 4.5, "#aaa", "#fff", "#55606d", "#fff"],
    ["欄位說明", 4.5, "#595959", "#fff", "#55606d", "#fff"],
    ["錯誤文字", 4.5, "#b03024", "#fff", "#b3261e", "#fff"],
    ["輸入框外框", 3, "#ccc", "#fff", "#6b7785", "#fff"],
    ["「訂會議室」按鈕的字", 4.5, "#333", "#eee", "#fff", "#1f5fbf"],
  ];
  for (const [what, min, a, b, c, d] of rows) {
    const [x, y] = [ratio(a, b), ratio(c, d)], ok = (r) => (r >= min ? "過　" : "沒過");
    console.log(`  改前 ${show(x).padStart(5)} ${ok(x)}  改後 ${show(y).padStart(5)} ${ok(y)}  門檻 ${min}  ${what}`);
  }
}
