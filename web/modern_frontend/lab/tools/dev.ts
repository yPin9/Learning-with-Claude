// 開發用：假後端＋Vite 開發伺服器（改檔即時更新）。
// 用法：node tools/dev.ts [--root app] [--port 5173] [--latency 毫秒] [--seed normal|large|dirty]
import path from "node:path";
import react from "@vitejs/plugin-react";
import { createServer } from "vite";
import { start } from "../server/api.ts";
import type { Seed } from "../server/data.ts";
import { LAB } from "./build.ts";

const arg = (k: string, d: string) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? (process.argv[i + 1] ?? d) : d; };
const api = await start({ latency: Number(arg("latency", "0")), seed: arg("seed", "normal") as Seed });
const vite = await createServer({
  root: path.join(LAB, arg("root", "app")), configFile: false, plugins: [react()], clearScreen: false,
  cacheDir: path.join(LAB, "node_modules/.vite"),
  server: { host: "127.0.0.1", port: Number(arg("port", "5173")), proxy: { "/api": api.url }, fs: { allow: [LAB] } },
});
await vite.listen();
console.log(`排程板：${vite.resolvedUrls?.local[0]}（假後端 ${api.url}，Ctrl-C 結束）`);
