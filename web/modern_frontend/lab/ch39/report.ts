// 編譯器處理了哪些函式、跳過哪些？建置時它不會告訴你，這支腳本把它的紀錄印出來。
// 用法：node ch39/report.ts [檔案或 overlay 目錄…]；不給參數就看 v1
import fs from "node:fs";
import path from "node:path";
import { transformSync } from "@babel/core";
import { compose } from "../tools/build.ts";

export type Row = { file: string; name: string; state: "編譯" | "跳過" | "沒有回報"; why: string };
type Event = { kind: string; fnName?: string | null; reason?: string; fnLoc?: { start: { line: number } } | null; detail?: { reason?: string; options?: { reason?: string } } };

export function inspect(file: string, options: Record<string, unknown> = {}): Row[] {
  const code = fs.readFileSync(file, "utf8"), events: Event[] = [];
  const logger = { logEvent: (_: string | null, e: Event) => { events.push(e); } };
  transformSync(code, { filename: file, configFile: false, babelrc: false, parserOpts: { plugins: ["jsx", "typescript"] }, plugins: [["babel-plugin-react-compiler", { ...options, logger }]] });
  const base = path.basename(file), rows: Row[] = [];
  // 名字像元件（大寫開頭）或 hook（use 開頭）的函式，都應該有一筆紀錄。沒有的就是它根本沒看。
  const wanted = [...code.matchAll(/^\s*(?:export (?:default )?)?(?:(?:const \w+ = memo\()?function |const )([A-Z]\w*|use[A-Z]\w*)(?=\(| = \()/gm)].map((m) => ({ name: m[1]!, line: code.slice(0, m.index + m[0].length).split("\n").length }));
  const nameAt = (e: Event) => e.fnName ?? wanted.findLast((w) => w.line <= (e.fnLoc?.start.line ?? 0))?.name ?? "?";
  const skip = (row: Row) => { if (!rows.some((r) => r.name === row.name && r.why === row.why)) rows.push(row); }; // 同一個原因可能報好幾次
  // 1.0.0 對 use no memo 的原因會印成 [object Object]，換成看得懂的字。
  for (const e of events) {
    if (e.kind === "CompileSuccess") rows.push({ file: base, name: nameAt(e), state: "編譯", why: "" });
    else if (e.kind === "CompileError" || e.kind === "CompileSkip") skip({ file: base, name: nameAt(e), state: "跳過", why: e.reason?.startsWith("Skipped due to") ? "原始碼寫了 use no memo" : e.reason ?? e.detail?.reason ?? e.detail?.options?.reason ?? e.kind });
  }
  for (const w of wanted) if (!rows.some((r) => r.name === w.name)) rows.push({ file: base, name: w.name, state: "沒有回報", why: "" });
  return rows;
}
/** 看「app ＋ overlay」的組合。 */
export function inspectApp(overlays: string[], options: Record<string, unknown> = {}): Row[] {
  const { dir, cleanup } = compose("app", overlays);
  try {
    const src = path.join(dir, "app/src"), files = fs.readdirSync(src).filter((f) => /\.tsx?$/.test(f) && !f.endsWith(".d.ts"));
    if (!files.length) throw new Error("一個檔案都沒看到");
    return files.flatMap((f) => inspect(path.join(src, f), options));
  } finally { cleanup(); }
}
export function print(rows: Row[], all = true): void {
  const n = (s: Row["state"]) => rows.filter((r) => r.state === s).length;
  console.log(`編譯 ${n("編譯")} 個，跳過 ${n("跳過")} 個，沒有回報 ${n("沒有回報")} 個`);
  for (const r of rows) if (all || r.state !== "編譯") console.log(`  ${r.state}  ${r.name}（${r.file}）${r.why ? `：${r.why}` : ""}`);
}
if (import.meta.main) {
  const args = process.argv.slice(2), files = args.filter((a) => /\.tsx?$/.test(a));
  if (files.length) print(files.flatMap((f) => inspect(path.resolve(f))));
  else print(inspectApp(args), false); // 整個 app 只列沒有編譯的
}
