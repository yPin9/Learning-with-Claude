// 大小預算。用法：node ch35/budget.ts <打包輸出目錄> --initial 80 [--total 120] [--forbid 會議室使用率]
// 數字是 gzip 後的 kB（1 kB = 1000 bytes）。超過、量不到、沒給上限，都以結束碼 1 收場。
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { gzipSync } from "node:zlib";
import { parseSync } from "vite";

export type File = { name: string; gzip: number };

/** 首頁一定會下載的 JavaScript：HTML 直接寫出來的，加上它們靜態匯入的。import() 不算。 */
export function initial(dir: string): File[] {
  const html = path.join(dir, "index.html");
  if (!fs.existsSync(html)) throw new Error(`${dir} 裡沒有 index.html`);
  const text = fs.readFileSync(html, "utf8"), seen = new Map<string, File>();
  const map: Record<string, string> = JSON.parse(/<script[^>]*type="importmap"[^>]*>([\s\S]*?)<\/script>/.exec(text)?.[1] ?? "{}").imports ?? {};
  const visit = (url: string, from: string): void => {
    if (/^https?:/.test(url)) throw new Error(`${url} 在別的網站，量不到大小`);
    const plain = path.posix.resolve("/", path.posix.dirname(from), url), name = (map[plain] ?? plain).slice(1); // 有 import map 就照它換
    if (seen.has(name)) return;
    const file = path.join(dir, name);
    if (!fs.existsSync(file)) throw new Error(`${from} 提到 ${name}，但檔案不存在`);
    const code = fs.readFileSync(file);
    seen.set(name, { name, gzip: gzipSync(code).length });
    const parsed = parseSync(name, code.toString("utf8"));
    if (parsed.errors[0]) throw new Error(`${name} 解析失敗：${parsed.errors[0].message}`);
    for (const i of parsed.module.staticImports) visit(i.moduleRequest.value, name);
    for (const e of parsed.module.staticExports) for (const x of e.entries) if (x.moduleRequest) visit(x.moduleRequest.value, name);
  };
  for (const [tag] of text.matchAll(/<(script|link)\b[^>]*>/g)) {
    const url = /\b(?:src|href)="([^"]+)"/.exec(tag)?.[1];
    if (url && (tag.startsWith("<script") || /rel="modulepreload"/.test(tag))) visit(url, "index.html");
  }
  if (!seen.size) throw new Error("index.html 沒有載入任何 JavaScript，量測無效");
  return [...seen.values()].sort((a, b) => b.gzip - a.gzip);
}
/** 全部的 JavaScript，包括用到才下載的。 */
export function everything(dir: string): File[] {
  return fs.readdirSync(dir, { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".js")).map((name) => ({ name, gzip: gzipSync(fs.readFileSync(path.join(dir, name))).length }));
}
export const sum = (files: File[]) => files.reduce((n, f) => n + f.gzip, 0) / 1000;

export type Limits = { initial: number; total?: number | undefined; forbid?: string[] | undefined };
/** 回傳問題清單，空的才算通過。 */
export function problems(dir: string, limits: Limits): string[] {
  for (const n of [limits.initial, limits.total ?? 1]) if (!(n > 0)) throw new Error("上限要是大於 0 的數字");
  const first = initial(dir), now = sum(first), all = sum(everything(dir)), out: string[] = [];
  if (now > limits.initial) out.push(`首頁 ${now.toFixed(1)} kB，超過上限 ${limits.initial} kB（最大的是 ${first[0]!.name}）`);
  if (limits.total && all > limits.total) out.push(`全部 ${all.toFixed(1)} kB，超過上限 ${limits.total} kB`);
  for (const word of limits.forbid ?? []) for (const f of first) if (fs.readFileSync(path.join(dir, f.name), "utf8").includes(word)) out.push(`首頁的 ${f.name} 含有「${word}」，這段應該用到才下載`);
  return out;
}

if (import.meta.main) {
  try {
    const { values, positionals } = parseArgs({ allowPositionals: true, options: { initial: { type: "string" }, total: { type: "string" }, forbid: { type: "string", multiple: true } } });
    const dir = positionals[0];
    if (!dir || !values.initial) throw new Error("用法：node ch35/budget.ts <打包輸出目錄> --initial 80 [--total 120] [--forbid 文字]");
    const found = problems(dir, { initial: Number(values.initial), total: values.total === undefined ? undefined : Number(values.total), forbid: values.forbid });
    for (const p of found) console.log(`超出預算：${p}`);
    if (!found.length) console.log(`預算內：首頁 ${sum(initial(dir)).toFixed(1)} kB，全部 ${sum(everything(dir)).toFixed(1)} kB`);
    process.exitCode = found.length ? 1 : 0;
  } catch (e) { console.log(`無法量測：${(e as Error).message}`); process.exitCode = 1; }
}
