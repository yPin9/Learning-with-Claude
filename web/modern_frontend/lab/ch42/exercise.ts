// 練習 1、2 的參考解答。
/** 只有這兩種名稱的自訂錯誤可以帶細節，而且細節是列舉出來的，不是自由文字。 */
export class BookingError extends Error {
  override name = "BookingError";
  readonly reason: "conflict" | "offline" | "server";
  constructor(reason: "conflict" | "offline" | "server", cause?: unknown) {
    super(`訂房失敗：${reason}`, { cause });
    this.reason = reason;
  }
}
/** 找出把變數拼進錯誤訊息的地方。粗略，但能放進 CI。 */
export function risky(source: string): string[] {
  return source.split("\n").flatMap((row, i) => (/new \w*Error\(\s*(`[^`]*\$\{|["'][^"']*["']\s*\+)/.test(row) ? [`${i + 1}: ${row.trim()}`] : []));
}
/** 一小時內的批次 → 值不值得叫人看：新出現的，或影響的造訪數夠多。 */
export function worth(rows: { fingerprint: string; visit: string }[], known: Set<string>, limit: number): { fingerprint: string; visits: number; why: string }[] {
  return [...Map.groupBy(rows, (r) => r.fingerprint)].flatMap(([fingerprint, g]) => {
    const visits = new Set(g.map((r) => r.visit)).size;
    const why = known.has(fingerprint) ? (visits >= limit ? "影響變大" : "") : "新出現";
    return why ? [{ fingerprint, visits, why }] : [];
  });
}
if (import.meta.main) {
  console.log(risky('throw new Error(`訂房失敗：${title}`);\nthrow new Error("訂房失敗");\nthrow new TypeError("讀不到 " + name);').join("\n"));
  const rows = [...Array.from({ length: 300 }, () => ({ fingerprint: "甲", visit: "v1" })), ...Array.from({ length: 12 }, (_, i) => ({ fingerprint: "乙", visit: `v${i}` })), { fingerprint: "丙", visit: "v5" }];
  for (const w of worth(rows, new Set(["甲", "乙"]), 10)) console.log(`${w.fingerprint}：${w.visits} 次造訪，${w.why}`);
}
