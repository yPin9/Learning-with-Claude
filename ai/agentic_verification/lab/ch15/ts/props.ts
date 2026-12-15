import fc from "fast-check";
import { allocate } from "./allocate.ts";

const amounts = fc.integer({ min: -1_000_000, max: 1_000_000 });
const weights = fc
  .array(fc.integer({ min: 0, max: 10 }), { minLength: 1, maxLength: 50 })
  .filter((ws) => ws.some((w) => w > 0));

// 規格 2、3：權重相同的人最多差 1 個最小單位
const fair = fc.property(amounts, weights, (total, ws) => {
  const shares = allocate(total, ws);
  for (const w of new Set(ws)) {
    const group = shares.filter((_, i) => ws[i] === w);
    if (Math.max(...group) - Math.min(...group) > 1) return false;
  }
  return true;
});

// 規格 1：總和不變
const total = fc.property(amounts, weights, (t, ws) => allocate(t, ws).reduce((a, b) => a + b, 0) === t);

const seed = Number(process.argv[2] ?? 42);
for (const [name, prop] of [["total", total], ["fair", fair]] as const) {
  try {
    fc.assert(prop, { seed });
    console.log(`${name}: passed`);
  } catch (e) {
    console.log(`${name}: ${(e as Error).message.split("\n").slice(0, 4).join("\n")}`);
  }
}

// 重播：把報告裡的 seed 與 path 原樣填回去，直接從縮小後的反例開始跑
if (process.argv[3]) {
  const out = fc.check(fair, { seed, path: process.argv[3] });
  console.log(`replay: failed=${out.failed} numRuns=${out.numRuns} counterexample=${JSON.stringify(out.counterexample)}`);
}
