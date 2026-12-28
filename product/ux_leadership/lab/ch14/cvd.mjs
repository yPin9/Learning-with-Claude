// 兩個只靠顏色區分的狀態，在色覺異常的人眼中還差多少？色差用 CIE76，越小越難分。
import { KINDS, simulate, difference, ratio, show } from "./color.mjs";

const pairs = [
  ["ch13 的成功／錯誤訊息", "#1e6b3a", "#b03024"],
  ["常見的月曆綠／紅", "#3a9d4f", "#d9534f"],
  ["拉開明暗的綠／紅", "#9bd8a5", "#a3201a"],
  ["改用藍／橘", "#1f5fbf", "#e08a1e"],
];
for (const [name, a, b] of pairs) {
  console.log(`${name}`);
  console.log(`  一般色覺      ${a} ${b}  色差 ${difference(a, b).toFixed(0).padStart(3)}  兩色互比 ${show(ratio(a, b))}:1`);
  for (const k of KINDS) { const [p, q] = [simulate(a, k), simulate(b, k)]; console.log(`  ${k}    ${p} ${q}  色差 ${difference(p, q).toFixed(0).padStart(3)}  兩色互比 ${show(ratio(p, q))}:1`); }
}
