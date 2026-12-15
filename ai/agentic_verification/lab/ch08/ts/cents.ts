// lint 訊息指向的三個函式：金額全程用整數分，不經過浮點數
export function parseCents(text: string): number {
  const m = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(text.trim());
  if (!m) throw new RangeError(`not a price with at most 2 decimals: ${text}`);
  const v = Number(m[2]) * 100 + Number((m[3] ?? "").padEnd(2, "0"));
  return m[1] ? -v : v;
}

// cents * num / den，四捨六入五成雙到整數分；BigInt 運算沒有精度問題
export function applyRate(cents: number, num: number, den: number): number {
  const p = BigInt(cents) * BigInt(num);
  const d = BigInt(den);
  let q = p / d; // BigInt 除法向 0 截斷
  const r = p % d;
  const twice = 2n * (r < 0n ? -r : r);
  if (twice > d || (twice === d && q % 2n !== 0n)) q += p < 0n ? -1n : 1n;
  return Number(q);
}

export function formatCents(c: number): string {
  const a = Math.abs(c);
  return `${c < 0 ? "-" : ""}${(a - (a % 100)) / 100}.${String(a % 100).padStart(2, "0")}`;
}
