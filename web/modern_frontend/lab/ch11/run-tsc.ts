// 在指定目錄執行真的 tsc，回傳結束碼與輸出。設定檔本身的錯誤也要看得到，所以不用 ch06/lens.ts。
import { spawnSync } from "node:child_process";
import path from "node:path";

export const HERE = import.meta.dirname;
const BIN = path.resolve(HERE, "../node_modules/typescript/bin/tsc");
export function tsc(dir: string, args: string[]): { code: number; output: string; errors: string[] } {
  const r = spawnSync(process.execPath, [BIN, ...args, "--pretty", "false"], { cwd: path.resolve(HERE, dir), encoding: "utf8" });
  if (r.status === null) throw new Error(`tsc 沒有正常結束：${r.signal}`);
  const output = (r.stdout + r.stderr).trim().replaceAll(`${HERE}/`, ""); // 絕對路徑每台電腦不同
  return { code: r.status, output, errors: output.split("\n").filter((l) => /error TS\d+/.test(l)) };
}
export function show(title: string, r: ReturnType<typeof tsc>): void {
  console.log(`${title}：結束碼 ${r.code}，${r.errors.length} 個錯誤`);
  for (const e of r.errors) console.log(`  ${e}`);
}
