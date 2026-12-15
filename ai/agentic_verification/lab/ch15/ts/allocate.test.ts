import fc from "fast-check";
import { expect, test } from "vitest";
import { allocate } from "./allocate.ts";

const amounts = fc.integer({ min: -1_000_000, max: 1_000_000 });
const weights = fc
  .array(fc.integer({ min: 0, max: 10 }), { minLength: 1, maxLength: 50 })
  .filter((ws) => ws.some((w) => w > 0));

test("總和不變", () => {
  fc.assert(fc.property(amounts, weights, (t, ws) => {
    expect(allocate(t, ws).reduce((a, b) => a + b, 0)).toBe(t);
  }), { seed: 42 });
});

test("權重相同的人最多差 1", () => {
  fc.assert(fc.property(amounts, weights, (t, ws) => {
    const shares = allocate(t, ws);
    for (const w of new Set(ws)) {
      const group = shares.filter((_, i) => ws[i] === w);
      expect(Math.max(...group) - Math.min(...group)).toBeLessThanOrEqual(1);
    }
  }), { seed: 42 });
});
