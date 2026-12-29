// 第二步：把圖上的模組寫成一個檔案。兩種寫法：wrap 每個模組包一層函式，hoist 全部攤平放進同一層。
import type { Edit, Module, Ref } from "./graph.ts";

export type Output = { code: string; map: string };
type Piece = { text: string; from?: Module }; // from 有值時，這一段的每一行都對得回原始檔

function apply(code: string, edits: Edit[]): string {
  let out = "", at = 0;
  for (const e of [...edits].sort((a, b) => a.start - b.start)) { out += code.slice(at, e.start) + e.text; at = e.end; }
  return out + code.slice(at);
}
/** 把用到某個名字的地方換成新寫法；{ label } 這種縮寫要展開成 { label: 新寫法 }。 */
const rename = (r: Ref, to: string): Edit => ({ start: r.start, end: r.end, text: r.short ? `${r.name}: ${to}` : to });

const RUNTIME = `const cache = {};
function load(id) {
  if (cache[id]) return cache[id];
  const exports = (cache[id] = {});
  modules[id](exports);
  return exports;
}`;

export function wrap(order: Module[]): Output {
  const pieces: Piece[] = [{ text: "const modules = {" }];
  for (const m of order) {
    const local = new Map(m.deps.map((d, i) => [d, `$${i}`]));
    const edits = m.refs.flatMap((r) => {
      const hit = m.imports.get(r.name);
      if (!hit) return [];
      const to = `${local.get(hit.from)}.${hit.name}`; // 每次用到都回去問，這就是即時綁定
      return [rename(r, r.call ? `(0, ${to})` : to)];
    });
    pieces.push({ text: `${JSON.stringify(m.id)}(exports) {` });
    for (const n of m.exports) pieces.push({ text: `  Object.defineProperty(exports, "${n}", { get: () => ${n} });` });
    for (const [d, name] of local) pieces.push({ text: `  const ${name} = load(${JSON.stringify(d)});` });
    pieces.push({ text: apply(m.code, [...m.cuts, ...edits]).trimEnd(), from: m }, { text: "}," });
  }
  pieces.push({ text: "};" }, { text: RUNTIME }, { text: `load(${JSON.stringify(order.at(-1)!.id)});` });
  return join(pieces);
}

export function hoist(order: Module[]): Output {
  // 全部放進同一層，名字就不能重複。先避開兩種：函式內部宣告過的，以及 document 這類全域名稱。
  const taken = new Set(order.flatMap((m) => [...m.inner, ...m.refs.map((r) => r.name).filter((n) => !m.top.has(n) && !m.imports.has(n))]));
  const final = new Map<string, string>(); // 「檔案 名字」→ 輸出時的名字
  for (const m of order) for (const n of m.top) {
    let name = n;
    for (let i = 1; taken.has(name); i++) name = `${n}$${i}`;
    taken.add(name);
    final.set(`${m.id} ${n}`, name);
  }
  const pieces = order.map((m): Piece => {
    const edits = m.refs.flatMap((r) => {
      const hit = m.imports.get(r.name), to = hit ? final.get(`${hit.from} ${hit.name}`) : final.get(`${m.id} ${r.name}`);
      if (hit && !to) throw new Error(`${m.id}：${hit.from} 沒有匯出 ${hit.name}`);
      return to && to !== r.name ? [rename(r, to)] : [];
    });
    return { text: apply(m.code, [...m.cuts, ...edits]).trimEnd(), from: m };
  });
  return join(pieces);
}

const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
/** source map 的數字編碼：最低位放正負號，每 5 個位元一個字元，第 6 個位元表示「還有」。 */
function vlq(n: number): string {
  let v = n < 0 ? (-n << 1) | 1 : n << 1, out = "";
  do { out += DIGITS[(v & 31) | (v > 31 ? 32 : 0)]; v >>= 5; } while (v);
  return out;
}

/** 接起所有片段，同時記下「輸出的這一行來自哪個檔案的哪一行」。只記到行，不記欄位。 */
function join(pieces: Piece[]): Output {
  const files = pieces.flatMap((p) => p.from ?? []), mappings: string[] = [];
  let file = 0, line = 0;
  for (const p of pieces) p.text.split("\n").forEach((_, i) => {
    if (!p.from) return mappings.push("");
    const f = files.indexOf(p.from);
    mappings.push(vlq(0) + vlq(f - file) + vlq(i - line) + vlq(0)); // 存的是和上一筆的差
    [file, line] = [f, i];
    return 0;
  });
  const map = { version: 3, sources: files.map((m) => m.id), sourcesContent: files.map((m) => m.code), names: [], mappings: mappings.join(";") };
  return { code: `${pieces.map((p) => p.text).join("\n")}\n`, map: JSON.stringify(map) };
}
