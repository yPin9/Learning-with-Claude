// 用八個標好答案的範例替 lint 打分數。範例是本章作者寫的，比例不代表真實網站。
import path from "node:path";
import { lint } from "./lint.mjs";

const BAD = (f) => !path.basename(f).includes("-ok-");
for (const render of [false, true]) {
  const res = await lint(["ch20/samples"], render);
  console.log(`[${render ? "靜態＋瀏覽器" : "只看原始碼"}]`);
  let tp = 0, fp = 0, fn = 0;
  for (const [f, xs] of res) {
    const hit = xs.some((x) => x.level === "error"), bad = BAD(f);
    if (hit && bad) tp++; else if (hit) fp++; else if (bad) fn++;
    const verdict = hit === bad ? "正確" : hit ? "誤報" : "漏報";
    console.log(`  ${verdict}  ${path.basename(f).padEnd(30)}${xs.map((x) => `${x.level}:${x.rule}`).join(" ")}`.trimEnd());
  }
  console.log(`  五個有問題的抓到 ${tp} 個，漏 ${fn} 個；三個正當的誤報 ${fp} 個`);
}
