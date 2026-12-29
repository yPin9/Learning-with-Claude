// 五十行的訊息格式化。支援 {name}、{n, plural, =0 {…} one {…} other {…}}，# 代表那個數字。
// 語法是 ICU MessageFormat 的一小部分；沒有巢狀的 select、沒有跳脫字元。
export type Values = Record<string, string | number>;
type Part = string | { name: string; cases?: Record<string, Part[]> };

function parse(src: string): Part[] {
  let i = 0;
  const fail = (why: string): never => { throw new Error(`訊息寫錯了（第 ${i + 1} 個字）：${why}：${src}`); };
  const word = () => { const m = /^\s*([=\w]+)\s*/.exec(src.slice(i)); if (!m) return fail("這裡要有名稱"); i += m[0].length; return m[1]!; }; // 樣式有一組括號，比對到就一定有值
  const parts = (inside: boolean): Part[] => {
    const out: Part[] = [];
    let text = "";
    while (i < src.length && src[i] !== "}") {
      if (src[i] === "{") { i++; if (text) out.push(text); text = ""; out.push(slot()); }
      else text += src[i++];
    }
    if (inside !== (src[i] === "}")) fail(inside ? "少了 }" : "多了 }");
    if (text) out.push(text);
    return out;
  };
  const slot = (): Part => {
    const name = word();
    if (src[i] === "}") { i++; return { name }; }
    if (src[i++] !== "," || word() !== "plural" || src[i++] !== ",") fail("只支援 plural");
    const cases: Record<string, Part[]> = {};
    while (src[i] !== "}") { const key = word(); if (src[i++] !== "{") fail("這裡要有 {"); cases[key] = parts(true); i++; }
    i++;
    if (!cases.other) fail("plural 一定要有 other");
    return { name, cases };
  };
  return parts(false);
}

export function formatter(locale: string, messages: Record<string, string>) {
  const plural = new Intl.PluralRules(locale), number = new Intl.NumberFormat(locale), cache = new Map<string, Part[]>();
  const render = (parts: Part[], v: Values, n?: number): string => parts.map((p) => {
    if (typeof p === "string") return n === undefined ? p : p.replaceAll("#", number.format(n));
    const value = v[p.name];
    if (value === undefined) throw new Error(`沒有給 ${p.name}`);
    if (!p.cases) return typeof value === "number" ? number.format(value) : value;
    return render(p.cases[`=${value}`] ?? p.cases[plural.select(Number(value))] ?? p.cases.other!, v, Number(value)); // parse 已保證有 other
  }).join("");
  return (key: string, values: Values = {}): string => {
    const src = messages[key];
    if (src === undefined) return key; // 漏翻時顯示鍵值：醜，但看得出來是哪一句
    let parts = cache.get(key);
    if (!parts) cache.set(key, (parts = parse(src)));
    return render(parts, values);
  };
}
