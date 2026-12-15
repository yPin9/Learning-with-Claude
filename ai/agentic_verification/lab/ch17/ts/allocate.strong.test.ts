// 照規格補的測試：公平性（同權重最多差 1）、權重 0 的人、負數金額、三種拒絕輸入。
import { expect, test } from "vitest";
import { allocate } from "./allocate";

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

test("even split", () => {
  expect(allocate(900, [1, 1, 1])).toEqual([300, 300, 300]);
});

test("remainder goes one cent at a time", () => {
  expect(allocate(1001, [1, 1, 1])).toEqual([334, 334, 333]);
  expect(allocate(1002, [1, 1, 1, 1, 1])).toEqual([201, 201, 200, 200, 200]);
});

test("weighted split", () => {
  expect(allocate(1000, [3, 1])).toEqual([750, 250]);
});

test("zero weight gets nothing, even from the remainder", () => {
  expect(allocate(11, [0, 1, 1])).toEqual([0, 6, 5]);
});

test("negative totals (refunds)", () => {
  const shares = allocate(-10, [1, 1, 1]);
  expect(sum(shares)).toBe(-10);
  expect(Math.max(...shares) - Math.min(...shares)).toBeLessThanOrEqual(1);
});

test("rejects bad input", () => {
  expect(() => allocate(1.5, [1])).toThrow("total must be an integer");
  expect(() => allocate(1, [])).toThrow("bad weights");
  expect(() => allocate(1, [1, -1])).toThrow("bad weights");
  expect(() => allocate(1, [0, 0])).toThrow("weights sum to zero");
});
