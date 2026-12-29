// 誰佔了多少：用 source map 把壓縮後的每一個位元組歸還給原始檔。
import fs from "node:fs";
import path from "node:path";
import { buildApp, kb, type BuildOptions } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";

const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
/** 解開 mappings：每一行有哪些欄位、各屬於第幾個檔案。格式的細節在 Ch 42。 */
function* segments(mappings: string): Generator<{ line: number; col: number; source: number }> {
  let source = 0;
  for (const [line, text] of mappings.split(";").entries()) {
    let col = 0;
    for (const seg of text.split(",")) {
      const nums: number[] = [];
      let value = 0, shift = 0;
      for (const ch of seg) {
        const d = DIGITS.indexOf(ch);
        value |= (d & 31) << shift;
        if (d & 32) { shift += 5; continue; }
        nums.push(value & 1 ? -(value >> 1) : value >> 1);
        value = shift = 0;
      }
      if (!nums.length) continue;
      col += nums[0]!; source += nums[1] ?? 0;
      yield { line, col, source: nums.length > 1 ? source : -1 };
    }
  }
}
/** 回傳「原始檔 → 位元組」。對不到的算在打包工具頭上。 */
export function attribute(dir: string): Map<string, number> {
  const out = new Map<string, number>(), add = (k: string, n: number) => { if (n) out.set(k, (out.get(k) ?? 0) + n); };
  const files = fs.readdirSync(dir, { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".js"));
  if (!files.length) throw new Error("沒有 JavaScript 可以分析");
  for (const f of files) {
    const lines = fs.readFileSync(path.join(dir, f), "utf8").replace(/\n?\/\/# sourceMappingURL=.*\n?$/, "").split("\n");
    const map = JSON.parse(fs.readFileSync(path.join(dir, `${f}.map`), "utf8")) as { sources: string[]; mappings: string };
    const at = [...segments(map.mappings)];
    if (!at.length) throw new Error(`${f} 的 source map 是空的`);
    lines.forEach((text, line) => {
      const here = at.filter((s) => s.line === line);
      add("打包工具加的", Buffer.byteLength(text.slice(0, here[0]?.col ?? text.length)));
      here.forEach((s, i) => add(s.source < 0 ? "打包工具加的" : map.sources[s.source]!, Buffer.byteLength(text.slice(s.col, here[i + 1]?.col ?? text.length))));
    });
  }
  return out;
}
/** 檔案歸到套件；自己的程式算一組。 */
export function owner(source: string): string {
  const pkg = source.split("node_modules/").at(-1)!;
  if (source.includes("node_modules/")) return pkg.split("/").slice(0, pkg.startsWith("@") ? 2 : 1).join("/");
  return /\/(app|shared)\//.test(source) ? "我們的程式" : "打包工具加的";
}

if (import.meta.main) {
  const measure = async (opts: BuildOptions) => {
    const built = await buildApp({ ...opts, config: { build: { sourcemap: true } } });
    try { return { by: attribute(built.dir), js: built.assets.filter((a) => a.name.endsWith(".js")) }; } finally { built.cleanup(); }
  };
  const v1 = await measure({}), total = v1.js.reduce((n, a) => n + a.bytes, 0), groups = new Map<string, number>();
  for (const [s, n] of v1.by) groups.set(owner(s), (groups.get(owner(s)) ?? 0) + n);
  console.log(`壓縮後 ${kb(total)}，各佔多少（gzip 之前）：`);
  for (const [name, n] of [...groups].sort((a, b) => b[1] - a[1])) {
    console.log(`${kb(n).padStart(9)}  ${String(Math.round((n / total) * 100)).padStart(3)}%  ${"█".repeat(Math.max(1, Math.round((n / total) * 40)))} ${name}`);
  }
  const top = [...v1.by].filter(([s]) => owner(s) === "zod").sort((a, b) => b[1] - a[1]).slice(0, 5);
  console.log(`zod 裡面最大的幾個檔：${top.map(([s, n]) => `${s.split("/zod/").at(-1)} ${kb(n)}`).join("、")}`);
  const mine = [...groups.values()].reduce((a, b) => a + b, 0);
  check("每個位元組都有歸屬", Math.abs(mine - total) < 200, `${mine} 對 ${total}`);
  finish();
}
