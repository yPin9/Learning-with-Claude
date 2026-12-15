// 凍結的 agent 翻譯（claude-haiku-5-5，2026-12-09），原始回覆見 lab/runs/ch20/haiku/result.json
export function split(total: number, n: number): number[] {
  if (n === 0) {
    throw new RangeError("integer division or modulo by zero");
  }
  if (n < 0) {
    throw new RangeError("list index out of range");
  }
  const q = Math.floor(total / n);
  const r = total - q * n;
  const shares: number[] = new Array(n).fill(q);
  shares[0] += r;
  return shares;
}
