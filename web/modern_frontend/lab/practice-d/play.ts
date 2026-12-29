// 自己動手玩：改檔後即時更新。用法：node practice-d/play.ts practice-d/my-picker
import path from "node:path";
import react from "@vitejs/plugin-react";
import { createServer } from "vite";
import { LAB } from "../tools/build.ts";
import { pickerFile } from "./build.ts";

const vite = await createServer({
  root: import.meta.dirname, configFile: false, plugins: [react()], clearScreen: false, cacheDir: path.join(LAB, "node_modules/.vite-practice-d"),
  resolve: { alias: { "@picker": pickerFile(process.argv[2]) } },
  server: { host: "127.0.0.1", port: 5174, fs: { allow: [LAB] } },
});
await vite.listen();
console.log(`選單：${vite.resolvedUrls?.local[0]}（Ctrl-C 結束）`);
