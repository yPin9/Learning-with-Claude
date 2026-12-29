// 舊網站的檔案＋某一步改過的檔案＋打包好的島＝可以上線的目錄。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { gzipSync } from "node:zlib";
import react from "@vitejs/plugin-react";
import { build } from "vite";

const HERE = import.meta.dirname;
export type Site = { dir: string; js: number; cleanup: () => void };
export async function assemble(step: string | null): Promise<Site> {
  const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch44-"))), cleanup = () => fs.rmSync(dir, { recursive: true, force: true });
  process.once("exit", cleanup);
  fs.cpSync(path.join(HERE, "legacy/public"), dir, { recursive: true });
  if (step) {
    const from = path.join(HERE, "steps", step);
    fs.cpSync(path.join(from, "public"), dir, { recursive: true });
    process.env.NODE_ENV = "production";
    await build({
      root: from, configFile: false, logLevel: "error", publicDir: false, plugins: [react()], define: { "process.env.NODE_ENV": '"production"' },
      build: { outDir: dir, emptyOutDir: false, lib: { entry: "src/entry.tsx", formats: ["es"], fileName: () => "island.js" }, minify: "oxc" },
    });
  }
  const html = fs.readFileSync(path.join(dir, "book.html"), "utf8"); // 只算這一頁真的會載入的
  const js = [...html.matchAll(/<script[^>]* src="\/([^"]+)"/g)].reduce((n, m) => n + gzipSync(fs.readFileSync(path.join(dir, m[1]!))).length, 0);
  return { dir, js, cleanup };
}
