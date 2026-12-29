// 型別檢查「app ＋ overlay」的組合。用法：node tools/typecheck.ts [overlay 目錄 …]
import { spawnSync } from "node:child_process";
import path from "node:path";
import { compose, LAB } from "./build.ts";

export function typecheck(overlays: string[] = [], root = "app"): { ok: boolean; output: string } {
  const { dir, cleanup } = compose(root, overlays);
  try {
    const r = spawnSync(process.execPath, [path.join(LAB, "node_modules/typescript/bin/tsc"), "-p", "tsconfig.json"], { cwd: dir, encoding: "utf8" });
    return { ok: r.status === 0, output: (r.stdout + r.stderr).trim() };
  } finally { cleanup(); }
}

if (import.meta.main) {
  const r = typecheck(process.argv.slice(2));
  console.log(r.ok ? "型別檢查通過" : r.output);
  process.exitCode = r.ok ? 0 : 1;
}
