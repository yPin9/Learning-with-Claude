// 組出一份 app 並用 Vite 打包。overlay 是「只放有改的檔案」的目錄，會蓋在 app/ 上面。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { gzipSync } from "node:zlib";
import react from "@vitejs/plugin-react";
import { build, type InlineConfig, type PluginOption } from "vite";

export const LAB = path.resolve(import.meta.dirname, "..");
export type Asset = { name: string; bytes: number; gzip: number };
export type Built = { dir: string; source: string; assets: Asset[]; ms: number; cleanup: () => void };
export type BuildOptions = {
  /** 根目錄，預設 app。要打包自己的小頁面就給 "ch12/page"（裡面要有 index.html）。 */
  root?: string;
  /** 依序蓋上去的目錄，例如 ["ch25/app"]。 */
  overlays?: string[];
  /** 額外的 Vite 外掛。 */
  plugins?: PluginOption[];
  /** 給 react() 外掛的選項，例如 { jsxImportSource: "/app/mini" }；給 false 就不用這個外掛。 */
  react?: Parameters<typeof react>[0] | false;
  /** 其餘 Vite 設定。 */
  config?: InlineConfig;
  minify?: boolean;
  /** development 版 React 會有警告與 StrictMode 雙重呼叫。 */
  mode?: "production" | "development";
};

/** 在暫存目錄擺出 app/、shared/、server/，並把 node_modules 連過去，讓相對路徑和原本一樣。 */
export function compose(root = "app", overlays: string[] = []): { dir: string; cleanup: () => void } {
  const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "felab-")));
  const cleanup = () => fs.rmSync(dir, { recursive: true, force: true });
  process.once("exit", cleanup); // 中途丟例外也不留暫存檔
  const copy = (from: string, to: string) => {
    const src = path.join(LAB, from);
    if (!fs.existsSync(src)) throw new Error(`找不到目錄 ${src}`);
    fs.cpSync(src, path.join(dir, to), { recursive: true });
  };
  copy(root, "app");
  for (const o of overlays) copy(o, "app");
  copy("shared", "shared");
  copy("server", "server");
  fs.symlinkSync(path.join(LAB, "node_modules"), path.join(dir, "node_modules"), "dir");
  fs.copyFileSync(path.join(LAB, "tsconfig.base.json"), path.join(dir, "tsconfig.json"));
  fs.writeFileSync(path.join(dir, "package.json"), '{ "type": "module" }\n');
  return { dir, cleanup };
}

export async function buildApp(opts: BuildOptions = {}): Promise<Built> {
  const { dir, cleanup } = compose(opts.root, opts.overlays);
  const out = path.join(dir, "dist"), mode = opts.mode ?? "production";
  const t = performance.now();
  // NODE_ENV 決定 React 用哪一版，Vite 只在環境變數沒設時才依 mode 決定，這裡直接指定並還原。
  const before = process.env.NODE_ENV;
  process.env.NODE_ENV = mode;
  try {
    const { build: b, ...rest } = opts.config ?? {};
    await build({
      root: path.join(dir, "app"), configFile: false, logLevel: "error", mode, ...rest,
      plugins: [opts.react === false ? [] : react(opts.react), ...(opts.plugins ?? [])],
      build: { outDir: out, emptyOutDir: true, minify: opts.minify === false ? false : "oxc", ...b },
    });
  } catch (e) { cleanup(); throw e; }
  finally { if (before === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = before; }
  const assets = fs.readdirSync(out, { recursive: true, encoding: "utf8" }).filter((f) => /\.(js|css|html)$/.test(f)).map((name): Asset => {
    const buf = fs.readFileSync(path.join(out, name));
    return { name, bytes: buf.length, gzip: gzipSync(buf).length };
  }).sort((a, b) => b.gzip - a.gzip);
  if (!assets.some((a) => a.name.endsWith(".html"))) { cleanup(); throw new Error("打包後沒有 HTML，設定大概寫錯了"); }
  return { dir: out, source: dir, assets, ms: performance.now() - t, cleanup };
}

export const kb = (n: number) => `${(n / 1000).toFixed(1)} kB`;

/** 把 .tsx 進入點建置成 Node 能跑的模組並載入（SSR 用）。entry 相對於 root，例如 "src/server.tsx"。 */
export async function loadServer<T>(entry: string, opts: Pick<BuildOptions, "root" | "overlays" | "mode"> = {}): Promise<T> {
  const { dir } = compose(opts.root, opts.overlays); // 載入的模組可能稍後才讀檔，所以留到程序結束才清
  const mode = opts.mode ?? "production";
  process.env.NODE_ENV = mode; // React 在載入時依它選版本，設了就不還原
  await build({
    root: path.join(dir, "app"), configFile: false, logLevel: "error", mode, plugins: [react()],
    build: { ssr: entry, outDir: path.join(dir, "server-dist"), minify: false, rolldownOptions: { output: { entryFileNames: "entry.js" } } },
  });
  return (await import(pathToFileURL(path.join(dir, "server-dist/entry.js")).href)) as T;
}
