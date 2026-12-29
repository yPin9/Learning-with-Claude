// 練習 1 的參考解答：舊寫法只准變少。變多就失敗；變少也要求更新基準，這樣才退不回去。
import fs from "node:fs";
import path from "node:path";

export function count(dir: string, pattern: RegExp): string[] {
  return fs.globSync("**/*.{ts,tsx}", { cwd: dir }).filter((f) => pattern.test(fs.readFileSync(path.join(dir, f), "utf8"))).toSorted();
}
export function ratchet(found: string[], baseline: number): string {
  if (found.length > baseline) return `失敗：從 ${baseline} 個變成 ${found.length} 個`;
  if (found.length < baseline) return `失敗：只剩 ${found.length} 個了，請把基準從 ${baseline} 改成 ${found.length}`;
  return `通過：還有 ${baseline} 個`;
}
if (import.meta.main) {
  const found = count(path.join(import.meta.dirname, "codemod/before"), /from ["']react-router-dom["']|import\(["']react-router-dom["']\)/);
  console.log(found.join("、"));
  for (const baseline of [4, 3, 5]) console.log(`基準 ${baseline}：${ratchet(found, baseline)}`);
}
