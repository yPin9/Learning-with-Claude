// BigInt 版：任意精度整數，語意照 Python 的 floor。BigInt 的 / 向零取整，所以自己修正。
export function split(total: bigint, n: bigint): bigint[] {
  let q = total / n;
  if ((total % n !== 0n) && ((total < 0n) !== (n < 0n))) q -= 1n;
  const r = total - q * n;
  const shares: bigint[] = Array(Number(n)).fill(q);
  shares[0] += r;
  return shares;
}
