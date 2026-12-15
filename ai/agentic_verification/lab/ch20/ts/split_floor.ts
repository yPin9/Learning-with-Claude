// 「小心的」翻譯：照 Python 的 floor 語意重寫 // 與 %。仍然用 number（IEEE 754 雙精度）。
export function split(total: number, n: number): number[] {
  const q = Math.floor(total / n);
  const r = total - q * n; // Python 的 %：結果和除數同號
  const shares: number[] = Array(n).fill(q);
  shares[0] += r;
  return shares;
}
