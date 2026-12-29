// 型別章共用的放大鏡（Ch 6–9）。用法：node ch06/lens.ts ch06 [檔名片段…]
//   行尾的「// 錯 TS2322」：宣告 tsc 應該在這一行報這個錯。多報、少報都算失敗。
//   註解「//   ^?」：印出箭頭正上方那個名字的型別，等於編輯器裡把滑鼠移上去。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { API } from "typescript/sync";

const LAB = path.resolve(import.meta.dirname, "..");
type Found = { file: string; line: number; code: string; text: string };

/** 用真的 tsc 檢查一個目錄，回傳每一條錯誤（續行併在同一條裡）。 */
export function tsc(project: string, args: string[] = []): { errors: Found[]; output: string } {
  const r = spawnSync(process.execPath, ["node_modules/typescript/bin/tsc", "-p", project, "--pretty", "false", ...args], { cwd: LAB, encoding: "utf8" });
  const output = (r.stdout + r.stderr).trimEnd();
  const errors: Found[] = [];
  for (const l of output.split("\n")) {
    const m = /^(.+?)\((\d+),\d+\): error (TS\d+):/.exec(l);
    if (m) errors.push({ file: m[1]!, line: Number(m[2]), code: m[3]!, text: l });
    else if (l.startsWith("error TS")) throw new Error(`tsc 沒有開始檢查：${l}`);
    else if (errors.length && l.startsWith("  ")) errors.at(-1)!.text += `\n${l}`;
  }
  if (r.status !== 0 && errors.length === 0) throw new Error(`tsc 失敗，但看不懂輸出：${output}`);
  return { errors, output };
}

/** 檔案裡預告的錯誤，格式「檔名:行號 代碼」。 */
function promised(file: string): string[] {
  return fs.readFileSync(path.join(LAB, file), "utf8").split("\n").flatMap((l, i) => [...(/\/\/ 錯 (.+)$/.exec(l)?.[1] ?? "").matchAll(/TS\d+/g)].map((m) => `${file}:${i + 1} ${m[0]}`));
}

/** 印出每個「^?」指著的名字的型別。 */
export function hover(project: string, files: string[]): string[] {
  const config = path.join(LAB, project, "tsconfig.json");
  using api = new API();
  using snapshot = api.createSnapshot({ openProjects: [config] });
  const checker = snapshot.getConfiguredProject(config)?.checker;
  if (!checker) throw new Error(`打不開 ${config}`);
  const out: string[] = [];
  for (const file of files) {
    const lines = fs.readFileSync(path.join(LAB, file), "utf8").split("\n");
    let offset = 0, above = 0;
    lines.forEach((l, i) => {
      const caret = /^\s*\/\/\s*\^\?/.test(l) ? l.indexOf("^") : -1;
      if (caret >= 0) {
        const at = above + caret;
        const abs = path.join(LAB, file);
        const symbol = checker.getSymbolAtPosition(abs, at);
        const type = checker.getTypeAtPosition(abs, at);
        if (!symbol || !type) throw new Error(`${file}:${i + 1} 的 ^? 沒有指到名字`);
        out.push(`${file}:${i}  ${symbol.name}: ${checker.typeToString(type, undefined, 1 | 1 << 23)}`); // 不截斷；別名展開成內容
      } else above = offset;
      offset += l.length + 1;
    });
  }
  return out;
}

if (import.meta.main) {
  const [project = "", ...only] = process.argv.slice(2);
  const files = fs.readdirSync(path.join(LAB, project)).filter((f) => /\.tsx?$/.test(f) && f !== "lens.ts" && (only.length === 0 || only.some((o) => f.includes(o)))).sort().map((f) => `${project}/${f}`);
  if (files.length === 0) throw new Error("沒有符合的檔案");
  const { errors } = tsc(project);
  const mine = errors.filter((e) => files.includes(e.file));
  for (const file of files) for (const e of mine) if (e.file === file) console.log(e.text);
  const want = files.flatMap(promised).sort(), got = mine.map((e) => `${e.file}:${e.line} ${e.code}`).sort();
  const missing = want.filter((w) => !got.includes(w)), extra = got.filter((g) => !want.includes(g));
  for (const line of hover(project, files)) console.log(line);
  for (const m of missing) console.log(`失敗  預告會錯卻沒錯：${m}`);
  for (const e of extra) console.log(`失敗  沒有預告的錯誤：${e}`);
  console.log(`${files.length} 個檔案，預告 ${want.length} 個錯誤，實際 ${got.length} 個${missing.length + extra.length ? "，對不上" : "，全部對上"}`);
  process.exitCode = missing.length + extra.length || (want.length === 0 && mine.length === 0 && only.length === 0) ? 1 : 0;
}
