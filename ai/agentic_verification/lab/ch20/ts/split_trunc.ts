// Ch 0 的 TypeScript split，原封不動加上 export：Python `//` 被翻成 Math.trunc（向零取整）。
export function split(total: number, n: number): number[] {
  const shares: number[] = Array(n).fill(Math.trunc(total / n));
  shares[0] += total % n;
  return shares;
}
