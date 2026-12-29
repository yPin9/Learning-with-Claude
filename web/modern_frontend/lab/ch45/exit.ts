// 退場成本：多少程式離開這個框架就要重寫。用法：node ch45/exit.ts [目錄…] [--framework react,react-dom]
import fs from "node:fs";
import path from "node:path";
import { stripTypeScriptTypes } from "node:module";
import { gzipSync } from "node:zlib";

const LAB = path.resolve(import.meta.dirname, "..");
process.removeAllListeners("warning"); // stripTypeScriptTypes 是實驗性 API
export type Report = { files: number; lines: number; bound: string[]; free: string[]; boundLines: number; apis: string[] };

export function measure(dirs: string[], framework = ["react", "react-dom"]): Report {
  const files = dirs.flatMap((d) => fs.readdirSync(path.resolve(LAB, d), { recursive: true, encoding: "utf8" }).filter((f) => /\.tsx?$/.test(f) && !f.endsWith(".d.ts")).map((f) => path.resolve(LAB, d, f)));
  if (!files.length) throw new Error(`${dirs.join("、")} 裡沒有 .ts 或 .tsx，比例沒有意義`);
  const text = new Map(files.map((f) => [f, fs.readFileSync(f, "utf8")]));
  const imports = (f: string) => [...text.get(f)!.matchAll(/^(?:import|export)\s(?:([^"';]*?)\sfrom\s)?["']([^"']+)["']/gm)].map((m) => ({ names: m[1] ?? "", from: m[2]! }));
  const isFramework = (from: string) => framework.some((p) => from === p || from.startsWith(`${p}/`));
  const bound = new Set(files.filter((f) => f.endsWith(".tsx") || imports(f).some((i) => isFramework(i.from))));
  // 匯入了框架專屬檔案的，也離不開它；一直往上追到沒有新的為止。只匯入型別不算。
  for (let grew = true; grew;) {
    grew = false;
    for (const f of files) if (!bound.has(f) && imports(f).some((i) => !i.names.startsWith("type ") && bound.has(path.resolve(path.dirname(f), i.from)))) { bound.add(f); grew = true; }
  }
  const count = (list: Iterable<string>) => [...list].reduce((n, f) => n + text.get(f)!.split("\n").filter((l) => l.trim() && !l.trim().startsWith("//")).length, 0);
  const apis = new Set(files.flatMap((f) => imports(f).filter((i) => isFramework(i.from) && !i.names.startsWith("type ")).flatMap((i) => i.names.replace(/[{}]/g, "").split(",").map((n) => n.trim()).filter((n) => n && !n.startsWith("type ")))));
  const name = (f: string) => path.basename(f);
  return { files: files.length, lines: count(files), boundLines: count(bound), bound: [...bound].map(name).sort(), free: files.filter((f) => !bound.has(f)).map(name).sort(), apis: [...apis].sort() };
}

if (import.meta.main) {
  const at = process.argv.indexOf("--framework"), framework = at > 0 ? process.argv[at + 1]!.split(",") : undefined;
  const dirs = process.argv.slice(2, at > 0 ? at : undefined);
  const targets = dirs.length ? [["你指定的目錄", dirs] as const] : [["排程板 v1", ["app/src", "shared"]] as const, ["練習 A（不用框架）", ["practice-a/solution", "shared"]] as const];
  for (const [label, d] of targets) {
    const r = measure([...d], framework);
    console.log(`${label}：${r.files} 個檔案、${r.lines} 行，框架專屬 ${r.boundLines} 行（${Math.round((r.boundLines / r.lines) * 100)}%）`);
    console.log(`  帶得走：${r.free.join("、")}`);
    console.log(`  用到的框架 API：${r.apis.length ? r.apis.join("、") : "無"}`);
  }
  if (!dirs.length) {
    // 檢查自己有牙齒：把 zod 也當成框架，report.ts 與匯入它的檔案就該被算進去。
    const base = measure(["app/src", "shared"]), more = measure(["app/src", "shared"], ["react", "react-dom", "zod"]);
    if (!more.bound.includes("report.ts") || base.bound.includes("report.ts")) throw new Error("分類沒有反應，結果不可信");
    const own = ["practice-a/solution/main.ts", "practice-a/solution/render.ts", "practice-a/solution/state.ts", "shared/domain.ts"].map((f) => gzipSync(stripTypeScriptTypes(fs.readFileSync(path.join(LAB, f), "utf8"))).length);
    console.log(`練習 A 送到瀏覽器的程式：未壓縮原始碼直接 gzip，${(own.reduce((a, b) => a + b) / 1000).toFixed(1)} kB`);
  }
}
