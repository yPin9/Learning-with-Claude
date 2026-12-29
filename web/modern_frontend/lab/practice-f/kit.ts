// 給好的管線：打包瀏覽器端、把 .tsx 變成 Node 能載入的模組。你的 site.ts 可以用，也可以不用。
import "../ch31/env.ts"; // 要排第一個：伺服器端的 React 固定用正式版
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import react from "@vitejs/plugin-react";
import { build, type InlineConfig } from "vite";
import { LAB } from "../tools/build.ts";

export type Bundle = { publicDir: string; js: string; css: string[] };
type Mode = "production" | "development";

function tempDir(): string {
  const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "felab-f-")));
  process.once("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

// Vite 依 NODE_ENV 選 React 的版本，而它是整個程序共用的，所以一次只打包一份。
let queue: Promise<unknown> = Promise.resolve();
function run(mode: Mode, config: InlineConfig): Promise<Awaited<ReturnType<typeof build>>> {
  const job = queue.then(async () => {
    const before = process.env.NODE_ENV;
    process.env.NODE_ENV = mode;
    try { return await build({ configFile: false, logLevel: "error", mode, plugins: [react()], ...config }); }
    finally { process.env.NODE_ENV = before; }
  });
  queue = job.catch(() => undefined);
  return job;
}

/** 打包瀏覽器端的程式。entry 是絕對路徑；js、css 是可以寫進 HTML 的網址。 */
export async function bundle(entry: string, mode: Mode): Promise<Bundle> {
  const outDir = tempDir();
  const result = await run(mode, {
    root: path.dirname(entry), publicDir: false,
    build: { outDir, emptyOutDir: true, minify: mode === "production" ? "oxc" : false, rolldownOptions: { input: entry } },
  });
  const files = [result].flat().flatMap((r) => ("output" in r ? r.output : []));
  const js = files.find((f) => f.type === "chunk" && f.isEntry);
  if (!js) throw new Error(`${entry} 打包後沒有進入點`);
  return { publicDir: outDir, js: `/${js.fileName}`, css: files.filter((f) => f.fileName.endsWith(".css")).map((f) => `/${f.fileName}`) };
}

/** 把 .tsx 建置成 Node 能執行的模組並載入。file 是絕對路徑。 */
export async function loadModule<T>(file: string): Promise<T> {
  const dir = tempDir();
  fs.symlinkSync(path.join(LAB, "node_modules"), path.join(dir, "node_modules"), "dir");
  await run("production", {
    root: path.dirname(file),
    build: { ssr: file, outDir: path.join(dir, "out"), minify: false, rolldownOptions: { output: { entryFileNames: "entry.mjs" } } },
  });
  return (await import(pathToFileURL(path.join(dir, "out/entry.mjs")).href)) as T; // 型別由呼叫的人說明
}
