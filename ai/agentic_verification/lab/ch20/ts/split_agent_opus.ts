// 凍結的 agent 翻譯（claude-opus-5-5，2026-12-09），原始回覆見 lab/runs/ch20/opus/result.json
export function split(total: number, n: number): number[] {
  if (n === 0) {
    throw new RangeError("integer division or modulo by zero");
  }
  // Python's // floors toward negative infinity.
  const quotient = Math.floor(total / n);
  // [x] * n with n <= 0 yields an empty list in Python.
  const shares: number[] = new Array(Math.max(n, 0)).fill(quotient);
  if (shares.length === 0) {
    throw new RangeError("list index out of range");
  }
  // Python's % result takes the sign of the divisor.
  const remainder = ((total % n) + n) % n;
  shares[0] += remainder;
  return shares;
}
