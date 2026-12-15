// tabsplit 的 allocate 移植成 TypeScript，並修好 B1：零頭一次發 1 分，輪流發給權重 > 0 的人。
export function allocate(total: number, weights: number[]): number[] {
  if (!Number.isSafeInteger(total)) throw new RangeError("total must be an integer");
  if (weights.length === 0 || weights.some((w) => w < 0)) throw new RangeError("bad weights");
  const wsum = weights.reduce((a, b) => a + b, 0);
  if (wsum === 0) throw new RangeError("weights sum to zero");
  // Math.floor 一律往負無限大捨去，所以 remainder 永遠 >= 0（負數金額也一樣）
  const shares = weights.map((w) => Math.floor((total * w) / wsum));
  let remainder = total - shares.reduce((a, b) => a + b, 0);
  for (let i = 0; remainder > 0; i = (i + 1) % weights.length) {
    if (weights[i] > 0) {
      shares[i] += 1;
      remainder -= 1;
    }
  }
  return shares;
}
