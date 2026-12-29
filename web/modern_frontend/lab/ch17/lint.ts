// lint 對 effect 的規則抓到什麼、漏了什麼：先跑四個寫錯的樣本，再跑排程板 v1。
import { spawnSync } from "node:child_process";
import { check, finish } from "../tools/check.ts";
import { LAB } from "../tools/build.ts";

type Report = { diagnostics: { code: string; filename: string; labels: { span: { line: number } }[] }[]; number_of_files: number };
function lint(target: string): { files: number; found: string[] } {
  const r = spawnSync("npx", ["oxlint", "-A", "all", "-D", "react/exhaustive-deps", "-D", "react/set-state-in-effect", "-f", "json", target], { cwd: LAB, encoding: "utf8" });
  const report = JSON.parse(r.stdout) as Report; // oxlint 自己的輸出，格式固定
  if (!report.number_of_files) throw new Error("一個檔案都沒查到");
  return { files: report.number_of_files, found: report.diagnostics.map((d) => `${d.filename.split("/").at(-1)}:${d.labels[0]?.span.line} ${d.code.replace(/.*\((.*)\)/, "$1")}`).sort() };
}
const sample = lint("ch17/lint-sample.tsx"), v1 = lint("app/src");
console.log(`四個寫錯的樣本，抓到 ${sample.found.length} 個\n  ${sample.found.join("\n  ")}`);
console.log(`排程板 v1 的 ${v1.files} 個檔案，抓到 ${v1.found.length} 個\n  ${v1.found.join("\n  ")}`);
check("沒有清理的訂閱，樣本和 v1 的 useLive.ts 都沒有被抓到", sample.found.length === 3 && !v1.found.some((f) => f.startsWith("useLive")));
finish();
