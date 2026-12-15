// 複製自 lab/ch15/ts/allocate.ts（Ch 15 的 TypeScript port）。
// tabsplit 的 allocate 移植到 TypeScript（照 Python 版逐行翻，連 B1 一起翻過來）。
// 金額用 number 表示最小單位；Math.trunc 是 Python `//` 最常見的「翻譯」，但它向零取整。
export function allocate(total: number, weights: number[]): number[] {
  if (weights.length === 0 || weights.some((w) => w < 0)) {
    throw new Error("weights must be non-negative and not all zero");
  }
  const wsum = weights.reduce((a, b) => a + b, 0);
  if (wsum === 0) throw new Error("weights must be non-negative and not all zero");
  const shares = weights.map((w) => Math.trunc((total * w) / wsum));
  const remainder = total - shares.reduce((a, b) => a + b, 0);
  shares[0] += remainder;
  return shares;
}
