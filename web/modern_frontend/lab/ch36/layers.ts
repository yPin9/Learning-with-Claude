// 排程板 v1 的 13 個問題，各由最便宜的哪一層抓到。每一項都要「v1 變紅、修正版變綠」才算數。
import { spawnSync } from "node:child_process";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { typecheck } from "../tools/typecheck.ts";
import { runTests } from "./run-tests.ts";

type Report = { diagnostics: { code: string; filename: string }[]; number_of_files: number };
function lint(dir: string): string[] {
  const r = spawnSync("npx", ["oxlint", "-f", "json", dir], { cwd: LAB, encoding: "utf8" }), report = JSON.parse(r.stdout) as Report; // oxlint 自己的輸出，格式固定
  if (!report.number_of_files) throw new Error("一個檔案都沒查到");
  return report.diagnostics.map((d) => `${d.filename.split("/").at(-1)} ${d.code.replace(/.*\((.*)\)/, "$1")}`);
}

const t0 = performance.now(), types = [typecheck([]), typecheck(["answers/fixed"])], t1 = performance.now();
console.log(`型別：v1 ${types[0]!.ok ? "0 個錯" : types[0]!.output}（${(t1 - t0).toFixed(0)} ms，兩個版本）`);
const before = lint("app/src"), after = lint("answers/fixed/src"), t2 = performance.now();
console.log(`lint：v1 ${before.length} 個，修正版 ${after.length} 個（${(t2 - t1).toFixed(0)} ms）\n  ${before.join("\n  ")}`);
const found: [id: string, layer: string][] = [["FE-02", "lint"], ["FE-11", "lint"]];
check("lint 在 v1 抓到 FE-02 與 FE-11，修正版沒有", ["useVisibleRooms.ts set-state-in-effect", "Slot.tsx click-events-have-key-events"].every((x) => before.includes(x) && !after.includes(x)));

const [v1, fixed] = await Promise.all([runTests("ch36/tests"), runTests("ch36/tests", ["answers/fixed"])]);
const LAYER: Record<string, string> = { "unit.test.ts": "單元", "component.test.tsx": "元件", "integration.test.tsx": "整合" };
const order = Object.keys(LAYER);
for (const c of fixed.cases.toSorted((a, b) => order.indexOf(a.file) - order.indexOf(b.file) || a.name.localeCompare(b.name))) {
  const old = v1.cases.find((x) => x.name === c.name)!, layer = LAYER[c.file]!; // 兩次跑的是同一批測試
  const id = c.name.match(/^FE-\d+/)?.[0];
  if (id) found.push([id, layer]);
  check(`${layer}  ${c.name}`, c.ok && old.ok === !id, `v1 ${old.ok ? "綠" : "紅"}、修正版 ${c.ok ? "綠" : "紅"}，${c.ms.toFixed(0)} ms`);
}
const rest = Array.from({ length: 13 }, (_, i) => `FE-${String(i + 1).padStart(2, "0")}`).filter((id) => !found.some(([f]) => f === id));
for (const layer of ["lint", "單元", "元件", "整合"]) console.log(`${layer}：${found.filter(([, l]) => l === layer).map(([id]) => id).sort().join("、")}`);
console.log(`還沒有測試守著：${rest.join("、")}`);
finish();
process.exit(); // Vitest 收尾時可能還留著計時器
