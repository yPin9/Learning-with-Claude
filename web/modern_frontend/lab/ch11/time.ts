// 檢查整個 lab 要多久？看檔案數與倍數，毫秒每台電腦不同。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { tsc } from "./run-tsc.ts";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "fe11-"));
const read = (output: string, name: string): number => {
  const m = new RegExp(`^${name}:\\s+([\\d.]+)`, "m").exec(output);
  if (!m) throw new Error(`診斷輸出裡沒有 ${name}`);
  return Number(m[1]);
};
const tscErrors = (output: string): string[] => output.split("\n").filter((l) => /error TS\d+/.test(l));
function measure(name: string, args: string[], times = 3): string[] {
  const runs = Array.from({ length: times }, () => tsc("..", ["-p", ".", "--extendedDiagnostics", ...args]).output);
  const best = (key: string): number => Math.min(...runs.map((o) => read(o, key))); // 取最快的一次：其他程式只會讓它變慢
  console.log(`${name}  檢查 ${best("Check time").toFixed(2)} 秒，全程 ${best("Total time").toFixed(2)} 秒，記憶體 ${Math.round(best("Memory used") / 1000)} MB`);
  return tscErrors(runs[0]!);
}
try {
  const files = tsc("..", ["-p", ".", "--listFilesOnly"]).output.split("\n");
  console.log(`讀進 ${files.length} 個檔案，其中自己寫的 ${files.filter((f) => !f.includes("node_modules")).length} 個`);
  measure("平常的設定，4 個 checker      ", ["--checkers", "4"]);
  measure("平常的設定，1 個 checker      ", ["--checkers", "1"]);
  const info = path.join(dir, "lab.tsbuildinfo"), keep = ["--incremental", "--tsBuildInfoFile", info];
  tsc("..", ["-p", ".", ...keep]);
  if (!fs.existsSync(info)) throw new Error("沒有產生 .tsbuildinfo，增量沒有生效");
  measure("增量，檔案都沒變              ", keep);
  const lib = measure("連套件的 .d.ts 也查，4 個     ", ["--skipLibCheck", "false", "--checkers", "4"], 2);
  measure("連套件的 .d.ts 也查，1 個     ", ["--skipLibCheck", "false", "--checkers", "1"], 2);
  if (!lib.length) throw new Error("預期套件的型別檔會有錯誤，前提變了，正文要改");
  console.log(`連套件也查時多出 ${lib.length} 個錯誤，來自：${[...new Set(lib.map((e) => /node_modules\/((?:@[^/]+\/)?[^/]+)/.exec(e)?.[1] ?? "自己的程式"))].join("、")}`);
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
