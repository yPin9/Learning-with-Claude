// 三個版本疊好之後各查一次型別。
import { typecheck } from "../tools/typecheck.ts";

const SETS: [string, string[]][] = [["ch33/site", []], ["ch33/site", ["ch33/login"]], ["ch33/site", ["ch33/fixed"]], ["ch33/closure", []]];
for (const [root, overlays] of SETS) {
  const r = typecheck(overlays, root);
  if (!r.ok) { console.log(root, overlays.join("＋"), r.output); process.exitCode = 1; }
}
console.log(process.exitCode ? "有型別錯誤" : `${SETS.length} 組型別檢查通過`);
