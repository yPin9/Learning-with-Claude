// 四種寫法各打包一次，比較使用者要下載多少。
import path from "node:path";
import { gzipSync } from "node:zlib";
import { build, type Rolldown } from "vite";
import { buildApp, kb } from "../tools/build.ts";

const NAMES = { "by-guard.ts": "手寫", "by-mini.ts": "迷你庫", "by-zod-mini.ts": "zod/mini", "by-zod.ts": "zod" };
for (const [file, name] of Object.entries(NAMES)) {
  const out = await build({
    configFile: false, logLevel: "error",
    build: { write: false, minify: "oxc", rolldownOptions: { input: path.join(import.meta.dirname, file), preserveEntrySignatures: "strict" } },
  }) as Rolldown.RolldownOutput; // 單一輸出、沒有開 watch，回傳的就是這個形狀
  const code = out.output.flatMap((o) => (o.type === "chunk" ? [o.code] : [])).join("");
  if (!code.includes("bookedFor")) throw new Error(`${name} 的檢查被打包工具刪掉了，量測無效`);
  const n = gzipSync(code).length;
  console.log(`${kb(n).padStart(8)}  ${"█".repeat(Math.max(1, Math.round(n / 500)))} ${name}`);
}
const js = async (overlays: string[]): Promise<number> => {
  const b = await buildApp({ overlays });
  b.cleanup();
  return b.assets.filter((a) => a.name.endsWith(".js")).reduce((s, a) => s + a.gzip, 0);
};
const before = await js([]), after = await js(["ch10/app"]);
console.log(`整個排程板：${kb(before)} → ${kb(after)}`);
