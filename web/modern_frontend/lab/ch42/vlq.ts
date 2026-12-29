// 自己把 source map 的 mappings 解開一段，再和 Node 內建的結果對答案。
import { SourceMap } from "node:module";
import { build } from "vite";
import { fileURLToPath } from "node:url";

const ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
/** 一段字母 → 幾個整數。每個字母 6 個位元：最高位說「後面還有」，其餘 5 位是數值；整個數的最低位是正負號。 */
export function vlq(text: string): number[] {
  const out: number[] = [];
  let value = 0, shift = 0;
  for (const c of text) {
    const n = ABC.indexOf(c);
    value += (n & 31) << shift;
    if (n & 32) { shift += 5; continue; }
    out.push(value & 1 ? -(value >> 1) : value >> 1);
    value = shift = 0;
  }
  return out;
}
export type Point = { line: number; col: number; source: number; fromLine: number; fromCol: number };
/** 分號換行、逗號換段；每一段存的是和上一段的差。欄位每行歸零，其餘三個一路累加。 */
export function decode(mappings: string): Point[] {
  let source = 0, fromLine = 0, fromCol = 0;
  return mappings.split(";").flatMap((row, line) => {
    let col = 0;
    return row.split(",").filter(Boolean).flatMap((seg): Point[] => {
      const [dCol = 0, dSource, dLine = 0, dFromCol = 0] = vlq(seg);
      col += dCol;
      if (dSource === undefined) return []; // 只有一個數字：這段是打包器自己加的，沒有來源
      source += dSource; fromLine += dLine; fromCol += dFromCol;
      return [{ line, col, source, fromLine, fromCol }];
    });
  });
}

if (import.meta.main) {
  const r = await build({ root: fileURLToPath(new URL("page", import.meta.url)), configFile: false, logLevel: "error", build: { write: false, sourcemap: true, rolldownOptions: { input: fileURLToPath(new URL("page/src/open.ts", import.meta.url)), preserveEntrySignatures: "strict" } } });
  const chunk = (Array.isArray(r) ? r : [r]).flatMap((x) => ("output" in x ? x.output : [])).find((o) => o.type === "chunk")!;
  const code = chunk.code.split("\n"), map = JSON.parse(JSON.stringify(chunk.map)) as ConstructorParameters<typeof SourceMap>[0];
  console.log(`壓縮後的第一行：${code[0]}\nmappings 開頭：${map.mappings.slice(0, 48)}…`);
  const src = map.sourcesContent[0]!.split("\n"), points = decode(map.mappings);
  let col = 0;
  console.log("字母｜解出的數字｜輸出第幾欄｜原始碼的位置");
  for (const [i, seg] of map.mappings.split(";")[0]!.split(",").slice(0, 6).entries()) {
    const p = points[i]!; col = p.col;
    console.log(`${seg}｜${vlq(seg).join(", ")}｜${col}：${code[0]!.slice(col, points[i + 1]?.col)}｜第 ${p.fromLine + 1} 行第 ${p.fromCol + 1} 欄：${src[p.fromLine]!.slice(p.fromCol, p.fromCol + 14)}`);
  }
  const node = new SourceMap(map);
  const same = points.filter((p) => { const e = node.findEntry(p.line, p.col); return "originalLine" in e && e.originalLine === p.fromLine && e.originalColumn === p.fromCol; }).length;
  console.log(`和 Node 內建的 SourceMap 比對：${same}/${points.length} 段相同`);
  if (!points.length || same !== points.length) process.exitCode = 1;
}
