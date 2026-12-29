// 每一組檔案疊好之後各查一次型別。ch32/hook 故意不查：TypeScript 看不出「伺服器元件用了 hook」。
import { typecheck } from "../tools/typecheck.ts";

const SETS: [string, string[]][] = [["app", ["ch32/rsc"]], ["app", ["ch32/rsc", "ch32/leak"]], ["app", ["ch32/client"]], ["app", ["ch32/client", "ch32/split"]], ["ch32/props", []]];
for (const [root, overlays] of SETS) {
  const r = typecheck(overlays, root);
  if (!r.ok) { console.log(root, overlays.join("＋"), r.output); process.exitCode = 1; }
}
const hook = typecheck(["ch32/rsc", "ch32/hook"]);
console.log(`${SETS.length} 組${process.exitCode ? "有型別錯誤" : "型別檢查通過"}；忘了 use client 的那組：${hook.ok ? "也通過，型別檢查抓不到" : hook.output}`);
