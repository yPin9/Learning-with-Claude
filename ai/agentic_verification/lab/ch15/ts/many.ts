// 同一個 fair property，seed 1..N 各跑一次，統計 fast-check 縮小後的反例有幾種
import fc from "fast-check";
import { allocate } from "./allocate.ts";

const amounts = fc.integer({ min: -1_000_000, max: 1_000_000 });
const weights = fc
  .array(fc.integer({ min: 0, max: 10 }), { minLength: 1, maxLength: 50 })
  .filter((ws) => ws.some((w) => w > 0));
const fair = fc.property(amounts, weights, (total, ws) => {
  const shares = allocate(total, ws);
  return [...new Set(ws)].every((w) => {
    const group = shares.filter((_, i) => ws[i] === w);
    return Math.max(...group) - Math.min(...group) <= 1;
  });
});

const n = Number(process.argv[2] ?? 30);
const counts = new Map<string, number>();
for (let seed = 1; seed <= n; seed++) {
  const out = fc.check(fair, { seed }); // check 不丟例外，回傳結果物件
  const key = out.failed ? JSON.stringify(out.counterexample) : "passed";
  counts.set(key, (counts.get(key) ?? 0) + 1);
}
const sorted = [...counts].sort((a, b) => b[1] - a[1]);
console.log(`${counts.size} 種不同的縮小結果；最常見的 5 種：`);
for (const [k, c] of sorted.slice(0, 5)) console.log(`${String(c).padStart(3)} × ${k}`);
