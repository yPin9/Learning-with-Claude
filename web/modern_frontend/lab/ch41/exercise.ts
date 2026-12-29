// 練習的參考解答：標出搜尋字、檢查外來網址。
export function pieces(text: string, query: string): { text: string; hit: boolean }[] {
  const out: { text: string; hit: boolean }[] = [], low = text.toLowerCase(), q = query.toLowerCase();
  let from = 0;
  for (let at = q ? low.indexOf(q) : -1; at >= 0; at = low.indexOf(q, from)) {
    if (at > from) out.push({ text: text.slice(from, at), hit: false });
    out.push({ text: text.slice(at, at + q.length), hit: true });
    from = at + q.length;
  }
  if (from < text.length) out.push({ text: text.slice(from), hit: false });
  return out;
}
/** 只放行 http 與 https；其餘回 null，畫面就只顯示文字。 */
export function webUrl(value: string): string | null {
  const url = URL.parse(value); // 相對網址會得到 null，因為外來的會議連結本來就該是完整的
  return url && (url.protocol === "https:" || url.protocol === "http:") ? url.href : null;
}
if (import.meta.main) {
  console.log(pieces("Tokyo 週會 tokyo", "TOKYO").map((p) => (p.hit ? `[${p.text}]` : p.text)).join(""));
  for (const v of ["https://meet.example/a", "javascript:alert(1)", " JaVaScRiPt:alert(1)", "java\nscript:alert(1)", "data:text/html,x", "//evil.example", "meet.example/a"]) console.log(`${JSON.stringify(v)} → ${webUrl(v) ?? "不做成連結"}`);
}
