// 拿上一個大版本的設定檔餵給現在的工具，看它是提醒你，還是直接停下來。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { build, createLogger, type InlineConfig } from "vite";

const LAB = path.resolve(import.meta.dirname, "..");
const logger = createLogger("warn"), seen: string[] = [];

logger.warn = logger.warnOnce = (m) => { seen.push(m); };
const vite7 = { esbuild: { jsx: "automatic" }, build: { rollupOptions: { output: { manualChunks: () => undefined } } } }; // 都是 Vite 7 的寫法
await build({ root: path.join(LAB, "ch44/steps/2"), configFile: false, logLevel: "warn", customLogger: logger, ...vite7, build: { write: false, lib: { entry: "src/entry.tsx", formats: ["es"], fileName: "x" }, ...vite7.build } } as InlineConfig);
console.log(`Vite 8 讀 Vite 7 的設定：打包成功，警告 ${seen.length} 則`);
for (const m of seen) console.log(`  ${m.split("\n")[0]}`);

const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch44-ts-")));
try {
  fs.writeFileSync(path.join(dir, "a.ts"), "export const a = 1;\n");
  const tsc = (options: object) => {
    fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ compilerOptions: { noEmit: true, ...options } }));
    return spawnSync(process.execPath, [path.join(LAB, "node_modules/typescript/bin/tsc"), "-p", dir, "--pretty", "false"], { encoding: "utf8" }).stdout.trim();
  };
  console.log("TypeScript 7 讀 TypeScript 5 的設定：");
  for (const o of [{ target: "es5" }, { moduleResolution: "node" }, { baseUrl: "./src" }, { target: "es5", ignoreDeprecations: "6.0" }]) console.log(`  ${JSON.stringify(o)} → ${tsc(o).split("\n")[0]!.replace(/^.*?error /, "") || "沒有錯誤"}`);
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
