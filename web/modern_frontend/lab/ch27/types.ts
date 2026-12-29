// 四個版本各自疊好再檢查型別。
import { typecheck } from "../tools/typecheck.ts";
import { VERSIONS } from "./versions.ts";

let bad = 0;
for (const [name, overlays] of VERSIONS) {
  const r = typecheck([...overlays], "ch27/mini");
  if (!r.ok) { bad++; console.log(name, r.output); }
}
console.log(bad ? `${bad} 個版本有型別錯誤` : `${VERSIONS.length} 個版本型別檢查通過`);
process.exitCode = bad ? 1 : 0;
