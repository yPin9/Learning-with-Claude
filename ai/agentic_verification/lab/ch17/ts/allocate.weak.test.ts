// 模仿 agent 常寫出的測試：只走 happy path、只驗總和。
import { expect, test } from "vitest";
import { allocate } from "./allocate";

test("even split", () => {
  expect(allocate(900, [1, 1, 1])).toEqual([300, 300, 300]);
});

test("total preserved", () => {
  const shares = allocate(1000, [1, 1, 1]);
  expect(shares.reduce((a, b) => a + b, 0)).toBe(1000);
});
