// 讀 ai_pm 課程凍結的模型輸出（150 筆 × 兩個 prompt 版本，合成句子），看三件事：錯在哪、要等多久、來源檢查抓得到多少。
// 不呼叫模型。那門課的題目刻意偏難，比例不能當成真實流量。
import fs from "node:fs";
import path from "node:path";
import { ROOMS } from "../app/server.mjs";
import { toCheck } from "./check.mjs";

const LAB = path.resolve(import.meta.dirname, "../../../../ai/ai_pm/lab");
const read = (f) => fs.readFileSync(path.join(LAB, f), "utf8").trim().split("\n").map(JSON.parse);
const text = Object.fromEntries(["testset_50", "analysis_100"].flatMap((f) => read(`data/requests/${f}.jsonl`)).map((r) => [r.id, r.text]));
const WRONG = /^(wrong_date|wrong_time|wrong_room|missing_equipment|over_capacity|wrong_action:(clarify|decline)->propose)$/; // 會訂錯、後端又擋不下（ai_pm Ch 33 的定義）
const load = (v) => { const g = read(`runs/${v}/grades.jsonl`); return read(`runs/${v}/results.jsonl`).map((r) => ({ ...r, bad: g.find((x) => x.id === r.id && x.rep === r.rep).reasons.some((x) => WRONG.test(x)) })); };

const v2 = load("testset_v2");
console.log("[提案錯了，後端規則也擋不下] testset_v2，150 筆");
for (const r of v2.filter((x) => x.bad)) console.log(`  「${text[r.id]}」\n    → ${r.output.room} ${r.output.date} ${r.output.start}–${r.output.end}`);

const s = v2.map((r) => r.duration_ms / 1000).sort((a, b) => a - b), share = (t) => `${Math.round(100 * s.filter((x) => x > t).length / s.length)}%`;
console.log(`[等多久] 中位數 ${((s[74] + s[75]) / 2).toFixed(1)} 秒，最長 ${s.at(-1).toFixed(1)} 秒；超過 1 秒 ${share(1)}、超過 5 秒 ${share(5)}、超過 10 秒 ${share(10)}`);

for (const [name, runs] of [["寫規則時看過的題目", ["testset_v1", "testset_v2"]], ["寫完規則才拿出來的題目", ["analysis_v0_dense", "analysis_v1", "analysis_v1_sparse"]]]) {
  const props = runs.flatMap(load).filter((r) => r.output.action === "propose").map((r) => ({ ...r, notes: toCheck(text[r.id], r.output, ROOMS) }));
  const bad = props.filter((r) => r.bad), good = props.filter((r) => !r.bad), hit = (a) => a.filter((r) => r.notes.length).length;
  console.log(`[來源檢查] ${name}：提案 ${props.length} 筆，錯的 ${bad.length} 筆`);
  console.log(`  錯的提案，有標出要看一眼的地方：${hit(bad)}/${bad.length}`);
  console.log(`  對的提案，也被標了：${hit(good)}/${good.length}`);
  for (const r of bad.filter((r) => !r.notes.length)) console.log(`  漏掉：「${text[r.id]}」→ ${r.output.room} ${r.output.date} ${r.output.start}–${r.output.end}`);
}
